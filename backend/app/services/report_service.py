import csv
import io
import os
from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from unicodedata import normalize
from uuid import UUID, uuid4

from openpyxl import Workbook
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models.cost import CostRecord
from app.models.subscription import AzureSubscription
from app.models.report import Report, ReportFormat, ReportType
from app.services.cost_service import CostService

settings = get_settings()


def safe_spreadsheet_text(value: str | None) -> str | None:
    if value:
        normalized = normalize("NFKC", value).lstrip("\ufeff")
        if normalized.startswith(("\t", "\r", "\n")) or normalized.lstrip().startswith(("=", "+", "-", "@")):
            return "'" + value
    return value


def safe_csv_rows(path: Path):
    """Neutralize text in existing CSV exports without changing numeric amounts."""
    with path.open(newline="", encoding="utf-8-sig") as file:
        buffer = io.StringIO(newline="")
        writer = csv.writer(buffer)
        for row in csv.reader(file):
            for column, cell in enumerate(row):
                if column == 4:
                    try:
                        if Decimal(cell).is_finite():
                            continue
                    except InvalidOperation:
                        pass
                row[column] = safe_spreadsheet_text(cell)
            writer.writerow(row)
            yield buffer.getvalue()
            buffer.seek(0)
            buffer.truncate()


class ReportService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.cost_service = CostService(db)

    async def generate(
        self, subscription_id: UUID, report_type: ReportType,
        format: ReportFormat, user_id: UUID,
    ) -> Report:
        os.makedirs(settings.REPORTS_DIR, exist_ok=True)
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        sub = await self.db.get(AzureSubscription, subscription_id)
        if sub is None:
            raise ValueError("Subscription not found")
        prefix = "Simulated " if sub.data_source == "demo" else ""
        title = f"{prefix}{report_type.value.title()} Cost Report - {timestamp}"
        file_id = uuid4().hex

        if format == ReportFormat.PDF:
            file_path = os.path.join(settings.REPORTS_DIR, f"report_{file_id}.pdf")
            await self._generate_pdf(subscription_id, title, file_path)
        elif format == ReportFormat.EXCEL:
            file_path = os.path.join(settings.REPORTS_DIR, f"report_{file_id}.xlsx")
            await self._generate_excel(subscription_id, file_path, sub.data_source)
        else:
            file_path = os.path.join(settings.REPORTS_DIR, f"report_{file_id}.csv")
            await self._generate_csv(subscription_id, file_path, sub.data_source)

        report = Report(
            subscription_id=subscription_id,
            report_type=report_type,
            title=title,
            file_path=file_path,
            format=format,
            generated_by=user_id,
        )
        self.db.add(report)
        await self.db.flush()
        return report

    async def get_reports(
        self, subscription_id: UUID | None = None, page: int = 1, page_size: int = 20
    ) -> tuple[list[Report], int]:
        query = select(Report)
        count_query = select(func.count()).select_from(Report)
        if subscription_id:
            query = query.where(Report.subscription_id == subscription_id)
            count_query = count_query.where(Report.subscription_id == subscription_id)

        total = (await self.db.execute(count_query)).scalar() or 0
        result = await self.db.execute(
            query.order_by(Report.generated_at.desc())
            .offset((page - 1) * page_size).limit(page_size)
        )
        return list(result.scalars().all()), total

    async def _generate_pdf(self, subscription_id: UUID, title: str, file_path: str) -> None:
        summary = await self.cost_service.get_summary(subscription_id)
        services = await self.cost_service.get_by_service(subscription_id)
        styles = getSampleStyleSheet()

        doc = SimpleDocTemplate(file_path, pagesize=letter)
        elements = [
            Paragraph(title, styles["Title"]),
            Spacer(1, 12),
            Paragraph("Executive Summary", styles["Heading2"]),
            Paragraph(
                f"Total Monthly Spend: ${summary.total_monthly_spend:,.2f}<br/>"
                f"Previous Month: ${summary.previous_month_spend:,.2f}<br/>"
                f"Growth: {summary.growth_percent}%",
                styles["Normal"],
            ),
            Spacer(1, 12),
            Paragraph("Spend by Service", styles["Heading2"]),
        ]

        table_data = [["Service", "Amount", "%"]]
        for s in services[:10]:
            table_data.append([s.service_name, f"${s.amount:,.2f}", f"{s.percentage}%"])

        table = Table(table_data, colWidths=[250, 100, 80])
        table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1976d2")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
            ("FONTSIZE", (0, 0), (-1, -1), 10),
        ]))
        elements.append(table)
        doc.build(elements)

    async def _generate_excel(self, subscription_id: UUID, file_path: str, source: str) -> None:
        wb = Workbook()
        ws = wb.active
        ws.title = "Cost Summary"

        summary = await self.cost_service.get_summary(subscription_id)
        ws.append(["Metric", "Value"])
        ws.append(["Data source", source])
        ws.append(["Total Monthly Spend", float(summary.total_monthly_spend)])
        ws.append(["Previous Month", float(summary.previous_month_spend)])
        ws.append(["Growth %", float(summary.growth_percent)])

        ws2 = wb.create_sheet("By Service")
        ws2.append(["Service", "Amount", "Percentage"])
        services = await self.cost_service.get_by_service(subscription_id)
        for s in services:
            ws2.append([s.service_name, float(s.amount), float(s.percentage)])
            ws2.cell(row=ws2.max_row, column=1).data_type = "s"

        wb.save(file_path)

    async def _generate_csv(self, subscription_id: UUID, file_path: str, source: str) -> None:
        today = date.today()
        start = today.replace(day=1)

        result = await self.db.execute(
            select(CostRecord).where(
                CostRecord.subscription_id == subscription_id,
                CostRecord.usage_date.between(start, today),
            ).order_by(CostRecord.usage_date)
        )
        records = result.scalars().all()

        with open(file_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["Date", "Service", "Resource Group", "Resource", "Amount", "Currency", "Data source"])
            for r in records:
                writer.writerow([
                    r.usage_date, safe_spreadsheet_text(r.service_name), safe_spreadsheet_text(r.resource_group),
                    safe_spreadsheet_text(r.resource_name), float(r.amount), safe_spreadsheet_text(r.currency), source,
                ])

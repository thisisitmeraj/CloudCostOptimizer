resource "azurerm_private_dns_zone" "postgresql" {
  name                = "costoptimizer.postgres.database.azure.com"
  resource_group_name = var.resource_group_name
  tags                = var.tags
}

resource "azurerm_private_dns_zone_virtual_network_link" "postgresql" {
  name                  = "postgresql-vnet-link"
  resource_group_name   = var.resource_group_name
  private_dns_zone_name = azurerm_private_dns_zone.postgresql.name
  virtual_network_id    = var.vnet_id
  tags                  = var.tags
}

resource "azurerm_postgresql_flexible_server" "main" {
  name                         = "psql-costoptimizer"
  resource_group_name          = var.resource_group_name
  location                     = var.location
  version                      = "15"
  delegated_subnet_id          = var.subnet_id
  private_dns_zone_id          = azurerm_private_dns_zone.postgresql.id
  administrator_login          = "costadmin"
  administrator_password       = var.admin_password
  storage_mb                   = 32768
  sku_name                     = "GP_Standard_D2s_v3"
  backup_retention_days        = 30
  geo_redundant_backup_enabled = true
  tags                         = var.tags

  depends_on = [azurerm_private_dns_zone_virtual_network_link.postgresql]
}

resource "azurerm_postgresql_flexible_server_database" "main" {
  name      = "costoptimizer"
  server_id = azurerm_postgresql_flexible_server.main.id
  charset   = "UTF8"
  collation = "en_US.utf8"
}

resource "azurerm_postgresql_flexible_server_configuration" "extensions" {
  name      = "azure.extensions"
  server_id = azurerm_postgresql_flexible_server.main.id
  value     = "UUID-OSSP"
}

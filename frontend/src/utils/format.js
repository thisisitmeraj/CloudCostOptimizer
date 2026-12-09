/**
 * Cost formatting utilities for the Cost Optimizer dashboard.
 */

const DEFAULT_CURRENCY = 'USD';
const DEFAULT_LOCALE = 'en-US';

/**
 * Format a number as currency.
 * @param {number} amount
 * @param {string} [currency=DEFAULT_CURRENCY]
 * @param {string} [locale=DEFAULT_LOCALE]
 * @returns {string}
 */
export function formatCurrency(amount, currency = DEFAULT_CURRENCY, locale = DEFAULT_LOCALE) {
  return new Intl.NumberFormat(locale, {
    style: 'currency',
    currency,
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  }).format(amount);
}

/**
 * Format a percentage change with sign.
 * @param {number} value - e.g. 12.5 for +12.5%
 * @returns {string}
 */
export function formatPercentChange(value) {
  const sign = value >= 0 ? '+' : '';
  return `${sign}${value.toFixed(1)}%`;
}

/**
 * Compact notation for large cost values (e.g. $1.2M).
 * @param {number} amount
 * @param {string} [currency=DEFAULT_CURRENCY]
 * @returns {string}
 */
export function formatCompactCurrency(amount, currency = DEFAULT_CURRENCY) {
  return new Intl.NumberFormat(DEFAULT_LOCALE, {
    style: 'currency',
    currency,
    notation: 'compact',
    maximumFractionDigits: 1,
  }).format(amount);
}

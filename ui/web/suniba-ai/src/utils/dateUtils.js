/**
 * Converts ISO week format (YYYY-Wxx) to the start date of that week (Monday)
 * @param {string} isoWeek - ISO week string like "2024-W03"
 * @returns {Date} - Date object representing the Monday of that week
 */
export function getWeekStartDate(isoWeek) {
  const [year, week] = isoWeek.split("-W").map(Number);

  // Find January 4th (always in week 1)
  const jan4 = new Date(year, 0, 4);

  // Find Monday of week 1
  const dayOfWeek = jan4.getDay(); // 0 = Sunday, 1 = Monday, etc.
  const daysToMonday = dayOfWeek === 0 ? -6 : 1 - dayOfWeek;
  const week1Monday = new Date(jan4);
  week1Monday.setDate(jan4.getDate() + daysToMonday);

  // Add (week - 1) weeks to get target week's Monday
  const targetMonday = new Date(week1Monday);
  targetMonday.setDate(week1Monday.getDate() + (week - 1) * 7);

  return targetMonday;
}

/**
 * Formats a date as "MMM DD" (e.g., "Jan 15")
 * @param {Date} date - Date object to format
 * @returns {string} - Formatted date string
 */
export function formatShortDate(date) {
  return date.toLocaleDateString("en-US", {
    month: "short",
    day: "numeric",
  });
}

/**
 * Converts ISO week format to readable date string
 * @param {string} isoWeek - ISO week string like "2024-W03"
 * @returns {string} - Formatted date like "Jan 15"
 */
export function formatWeekLabel(isoWeek) {
  const startDate = getWeekStartDate(isoWeek);
  return formatShortDate(startDate);
}

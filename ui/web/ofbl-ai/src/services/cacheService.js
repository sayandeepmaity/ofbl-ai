const CACHE_KEYS = {
  DEPARTMENTS: 'departments_cache',
  DEPARTMENTS_TIMESTAMP: 'departments_cache_timestamp',
};

const CACHE_DURATION = 24 * 60 * 60 * 1000; // 24 hours

export const cacheService = {
  getDepartments: () => {
    const timestamp = sessionStorage.getItem(CACHE_KEYS.DEPARTMENTS_TIMESTAMP);
    const cached = sessionStorage.getItem(CACHE_KEYS.DEPARTMENTS);

    if (!timestamp || !cached) return null;

    const age = Date.now() - parseInt(timestamp, 10);
    if (age > CACHE_DURATION) {
      cacheService.clearDepartments();
      return null;
    }

    return JSON.parse(cached);
  },

  setDepartments: (departments) => {
    sessionStorage.setItem(CACHE_KEYS.DEPARTMENTS, JSON.stringify(departments));
    sessionStorage.setItem(CACHE_KEYS.DEPARTMENTS_TIMESTAMP, Date.now().toString());
  },

  clearDepartments: () => {
    sessionStorage.removeItem(CACHE_KEYS.DEPARTMENTS);
    sessionStorage.removeItem(CACHE_KEYS.DEPARTMENTS_TIMESTAMP);
  },

  clearAll: () => {
    sessionStorage.clear();
  },
};

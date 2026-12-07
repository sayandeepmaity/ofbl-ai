/**
 * Filter blocks based on user's role localities
 * @param {Array} blocks - Array of block objects from block-gp-village.json
 * @param {Array} userRoles - User's roles with localities
 * @returns {Array} - Filtered blocks the user can access
 */
export function getAccessibleBlocks(blocks, userRoles) {
  if (!userRoles || userRoles.length === 0) return [];

  // Check if user has admin role (admin has access to everything)
  const isAdmin = userRoles.some(r => r.name === 'admin');
  if (isAdmin) return blocks;

  // Get all departmental roles
  const deptRoles = userRoles.filter(r => r.is_departmental);
  if (deptRoles.length === 0) return [];

  // Collect accessible block names from all role localities
  const accessibleBlockNames = new Set();

  for (const role of deptRoles) {
    if (!role.localities || role.localities.length === 0) {
      // No locality restriction means all blocks are accessible for this role
      return blocks;
    }

    for (const loc of role.localities) {
      if (loc.block) {
        accessibleBlockNames.add(loc.block);
      } else {
        // No block specified means all blocks
        return blocks;
      }
    }
  }

  return blocks.filter(b => accessibleBlockNames.has(b.name));
}

/**
 * Filter GPs based on user's role localities within a block
 * @param {Object} block - Block object containing GPs
 * @param {Array} userRoles - User's roles with localities
 * @returns {Array} - Filtered GPs the user can access
 */
export function getAccessibleGPs(block, userRoles) {
  if (!block || !block.GPs) return [];
  if (!userRoles || userRoles.length === 0) return [];

  const isAdmin = userRoles.some(r => r.name === 'admin');
  if (isAdmin) return block.GPs;

  const deptRoles = userRoles.filter(r => r.is_departmental);
  if (deptRoles.length === 0) return [];

  const accessibleGPNames = new Set();
  let hasAllGPsAccess = false;

  for (const role of deptRoles) {
    if (!role.localities || role.localities.length === 0) {
      hasAllGPsAccess = true;
      break;
    }

    for (const loc of role.localities) {
      if (loc.block === block.name) {
        if (!loc.gp) {
          // No GP specified means all GPs in this block
          hasAllGPsAccess = true;
          break;
        }
        accessibleGPNames.add(loc.gp);
      }
    }

    if (hasAllGPsAccess) break;
  }

  if (hasAllGPsAccess) return block.GPs;
  return block.GPs.filter(gp => accessibleGPNames.has(gp.name));
}

/**
 * Filter villages based on user's role localities within a GP
 * @param {Object} gp - GP object containing villages
 * @param {string} blockName - Name of the parent block
 * @param {Array} userRoles - User's roles with localities
 * @returns {Array} - Filtered villages the user can access
 */
export function getAccessibleVillages(gp, blockName, userRoles) {
  if (!gp || !gp.villages) return [];
  if (!userRoles || userRoles.length === 0) return [];

  const isAdmin = userRoles.some(r => r.name === 'admin');
  if (isAdmin) return gp.villages;

  const deptRoles = userRoles.filter(r => r.is_departmental);
  if (deptRoles.length === 0) return [];

  const accessibleVillageNames = new Set();
  let hasAllVillagesAccess = false;

  for (const role of deptRoles) {
    if (!role.localities || role.localities.length === 0) {
      hasAllVillagesAccess = true;
      break;
    }

    for (const loc of role.localities) {
      if (loc.block === blockName && loc.gp === gp.name) {
        if (!loc.village) {
          // No village specified means all villages in this GP
          hasAllVillagesAccess = true;
          break;
        }
        accessibleVillageNames.add(loc.village);
      } else if (loc.block === blockName && !loc.gp) {
        // Has block access without GP restriction
        hasAllVillagesAccess = true;
        break;
      }
    }

    if (hasAllVillagesAccess) break;
  }

  if (hasAllVillagesAccess) return gp.villages;
  return gp.villages.filter(v => accessibleVillageNames.has(v.name));
}

/**
 * Format locality filter for display
 * @param {Object} filter - Filter object with block, gp, village
 * @returns {string} - Formatted display string
 */
export function formatLocalityFilter(filter) {
  const parts = [filter.block];
  if (filter.gp) {
    parts.push(filter.gp);
    if (filter.village) {
      parts.push(filter.village);
    } else {
      parts.push('All Villages');
    }
  } else {
    parts.push('All GPs');
    parts.push('All Villages');
  }
  return parts.join(' > ');
}

/**
 * Convert filter to query param format
 * @param {Object} filter - Filter object with block, gp, village
 * @returns {string} - Query param string "block:gp:village"
 */
export function filterToQueryParam(filter) {
  return `${filter.block || ''}:${filter.gp || ''}:${filter.village || ''}`;
}

/**
 * Convert array of filters to query param string
 * @param {Array} filters - Array of filter objects
 * @returns {string} - Comma-separated query param string
 */
export function filtersToQueryParam(filters) {
  if (!filters || filters.length === 0) return '';
  return filters.map(filterToQueryParam).join(',');
}

/**
 * Parse query param string back to filter object
 * @param {string} param - Query param string "block:gp:village"
 * @returns {Object} - Filter object with block, gp, village
 */
export function parseQueryParamToFilter(param) {
  const parts = param.split(':');
  return {
    block: parts[0] || null,
    gp: parts[1] || null,
    village: parts[2] || null,
  };
}

/**
 * Parse comma-separated query param string to array of filters
 * @param {string} param - Comma-separated query param string
 * @returns {Array} - Array of filter objects
 */
export function parseLocalitiesParam(param) {
  if (!param) return [];
  return param.split(',')
    .map(parseQueryParamToFilter)
    .filter(f => f.block); // Only include valid filters with at least a block
}

/**
 * Get unique departments from user roles
 * @param {Array} userRoles - User's roles
 * @returns {Array} - Array of department names
 */
export function getUserDepartments(userRoles) {
  if (!userRoles) return [];
  return userRoles
    .filter(r => r.is_departmental)
    .map(r => r.name);
}

/**
 * Format date for display
 * @param {string} dateString - ISO date string
 * @returns {string} - Formatted date string
 */
export function formatDate(dateString) {
  if (!dateString) return '-';
  const date = new Date(dateString);
  return date.toLocaleDateString('en-IN', {
    year: 'numeric',
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  });
}

/**
 * Get status badge color classes
 * @param {string} status - Complaint status
 * @returns {string} - Tailwind CSS classes
 */
export function getStatusColor(status) {
  switch (status) {
    case 'pending':
      return 'bg-yellow-100 text-yellow-800';
    case 'in_progress':
      return 'bg-blue-100 text-blue-800';
    case 'completed':
      return 'bg-green-100 text-green-800';
    case 'invalid':
      return 'bg-red-100 text-red-800';
    case 'moved_to_janasunani':
      return 'bg-purple-100 text-purple-800';
    default:
      return 'bg-gray-100 text-gray-800';
  }
}

/**
 * Format status for display
 * @param {string} status - Complaint status
 * @returns {string} - Formatted status string
 */
export function formatStatus(status) {
  switch (status) {
    case 'pending':
      return 'Pending';
    case 'in_progress':
      return 'In Progress';
    case 'completed':
      return 'Completed';
    case 'invalid':
      return 'Invalid';
    case 'moved_to_janasunani':
      return 'Moved to Janasunani';
    default:
      return status;
  }
}

/**
 * Format phone number - strip "91" prefix if length is 12
 * @param {string} phoneNumber - Raw phone number
 * @returns {string} - Formatted phone number
 */
export function formatPhoneNumber(phoneNumber) {
  if (!phoneNumber) return '';
  if (phoneNumber.length === 12 && phoneNumber.startsWith('91')) {
    return phoneNumber.slice(2);
  }
  return phoneNumber;
}

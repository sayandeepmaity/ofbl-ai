import { useState, useRef } from 'react';
import DatePicker from 'react-datepicker';
import 'react-datepicker/dist/react-datepicker.css';
import { FunnelIcon, MagnifyingGlassIcon, ArrowDownTrayIcon } from '@heroicons/react/20/solid';
import LocalityCascade from './LocalityCascade';
import FilterChip from './FilterChip';
import Select from '../common/Select';
import { formatLocalityFilter, getUserDepartments } from '../../utils/localityUtils';

const STATUS_OPTIONS = [
  { value: '', label: 'All Statuses' },
  { value: 'pending', label: 'Pending' },
  { value: 'in_progress', label: 'In Progress' },
  { value: 'completed', label: 'Completed' },
  { value: 'invalid', label: 'Invalid' },
  { value: 'moved_to_janasunani', label: 'Moved to Janasunani' },
];

export default function FilterPanel({
  localityData,
  userRoles,
  onApplyFilter,
  onExport,
  onClearFilters,
  isAdmin,
  loading = false,
  initialFilters = null,
}) {
  const localityCascadeRef = useRef(null);
  const [localityFilters, setLocalityFilters] = useState(initialFilters?.localities || []);
  const [status, setStatus] = useState(initialFilters?.status || '');
  const [department, setDepartment] = useState(initialFilters?.department || '');
  const [search, setSearch] = useState(initialFilters?.search || '');
  const [createdAfter, setCreatedAfter] = useState(
    initialFilters?.created_after ? new Date(initialFilters.created_after) : null
  );
  const [createdBefore, setCreatedBefore] = useState(
    initialFilters?.created_before ? new Date(initialFilters.created_before) : null
  );

  // Get department options based on user roles
  const userDepartments = getUserDepartments(userRoles);
  const departmentOptions = [
    { value: '', label: 'All Departments' },
    ...userDepartments.map(d => ({ value: d, label: d })),
  ];

  const formatDateParam = (date) => {
    if (!date) return '';
    return date.toISOString().split('T')[0];
  };

  const handleAddLocality = (locality) => {
    const exists = localityFilters.some(
      f => f.block === locality.block && f.gp === locality.gp && f.village === locality.village
    );
    if (!exists) {
      setLocalityFilters([...localityFilters, locality]);
    }
  };

  const handleRemoveLocality = (index) => {
    setLocalityFilters(localityFilters.filter((_, i) => i !== index));
  };

  const handleApplyFilter = () => {
    let filtersToApply = localityFilters;
    const pendingSelection = localityCascadeRef.current?.getPendingSelection();

    if (pendingSelection) {
      const exists = localityFilters.some(
        f => f.block === pendingSelection.block &&
             f.gp === pendingSelection.gp &&
             f.village === pendingSelection.village
      );
      if (!exists) {
        filtersToApply = [...localityFilters, pendingSelection];
        setLocalityFilters(filtersToApply);
      }
      localityCascadeRef.current.clearSelection();
    }

    onApplyFilter({
      localities: filtersToApply,
      status,
      department,
      search,
      created_after: formatDateParam(createdAfter),
      created_before: formatDateParam(createdBefore),
    });
  };

  const handleKeyPress = (e) => {
    if (e.key === 'Enter') {
      handleApplyFilter();
    }
  };

  const handleExport = () => {
    onExport({
      localities: localityFilters,
      status,
      department,
      search,
      created_after: formatDateParam(createdAfter),
      created_before: formatDateParam(createdBefore),
    });
  };

  const clearFilters = () => {
    setLocalityFilters([]);
    setStatus('');
    setDepartment('');
    setSearch('');
    setCreatedAfter(null);
    setCreatedBefore(null);
    const clearedFilters = {
      localities: [],
      status: '',
      department: '',
      search: '',
      created_after: '',
      created_before: '',
    };
    onApplyFilter(clearedFilters);
    if (onClearFilters) {
      onClearFilters(clearedFilters);
    }
  };

  const hasFilters = localityFilters.length > 0 || status || department || search || createdAfter || createdBefore;

  return (
    <div className="bg-white shadow rounded-lg p-4 space-y-4">
      {/* Locality cascade */}
      <div>
        <h3 className="text-sm font-medium text-gray-700 mb-2">Filter by Location</h3>
        <LocalityCascade
          ref={localityCascadeRef}
          localityData={localityData}
          userRoles={userRoles}
          onAdd={handleAddLocality}
          disabled={loading}
        />
      </div>

      {/* Selected locality filters */}
      {localityFilters.length > 0 && (
        <div>
          <h4 className="text-xs font-medium text-gray-500 mb-2">Selected Locations:</h4>
          <div className="flex flex-wrap gap-2">
            {localityFilters.map((filter, index) => (
              <FilterChip
                key={`${filter.block}-${filter.gp}-${filter.village}-${index}`}
                label={formatLocalityFilter(filter)}
                onRemove={() => handleRemoveLocality(index)}
              />
            ))}
          </div>
        </div>
      )}

      {/* Additional filters */}
      <div className="flex flex-wrap items-end gap-3 pt-2 border-t border-gray-200">
        <Select
          label="Status"
          value={status}
          onChange={setStatus}
          options={STATUS_OPTIONS}
          className="w-full sm:w-44"
        />
        {(isAdmin || userDepartments.length > 1) && (
          <Select
            label="Department"
            value={department}
            onChange={setDepartment}
            options={departmentOptions}
            className="w-full sm:w-64"
          />
        )}
        <div className="w-full sm:w-64">
          <label className="block text-sm font-medium text-gray-700 mb-1">Search</label>
          <div className="relative">
            <div className="pointer-events-none absolute inset-y-0 left-0 flex items-center pl-3">
              <MagnifyingGlassIcon className="h-5 w-5 text-gray-400" aria-hidden="true" />
            </div>
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              onKeyPress={handleKeyPress}
              placeholder="Search complaints..."
              className="input-field pl-10"
            />
          </div>
        </div>
        <div className="w-full sm:w-auto">
          <label className="block text-sm font-medium text-gray-700 mb-1">From Date</label>
          <DatePicker
            selected={createdAfter}
            onChange={(date) => setCreatedAfter(date)}
            selectsStart
            startDate={createdAfter}
            endDate={createdBefore}
            maxDate={createdBefore || new Date()}
            dateFormat="dd/MM/yyyy"
            placeholderText="From date"
            className="input-field w-full sm:w-36"
            isClearable
          />
        </div>
        <div className="w-full sm:w-auto">
          <label className="block text-sm font-medium text-gray-700 mb-1">To Date</label>
          <DatePicker
            selected={createdBefore}
            onChange={(date) => setCreatedBefore(date)}
            selectsEnd
            startDate={createdAfter}
            endDate={createdBefore}
            minDate={createdAfter}
            maxDate={new Date()}
            dateFormat="dd/MM/yyyy"
            placeholderText="To date"
            className="input-field w-full sm:w-36"
            isClearable
          />
        </div>
      </div>

      {/* Action buttons */}
      <div className="flex flex-wrap items-center gap-3 pt-2 border-t border-gray-200">
        <button
          type="button"
          onClick={handleApplyFilter}
          disabled={loading}
          className="btn-primary flex items-center"
        >
          <FunnelIcon className="h-4 w-4 mr-1" />
          Apply Filter
        </button>
        {hasFilters && (
          <button
            type="button"
            onClick={clearFilters}
            disabled={loading}
            className="btn-secondary"
          >
            Clear Filters
          </button>
        )}
        <button
          type="button"
          onClick={handleExport}
          disabled={loading}
          className="btn-secondary flex items-center ml-auto"
        >
          <ArrowDownTrayIcon className="h-4 w-4 mr-1" />
          Export to Excel
        </button>
      </div>
    </div>
  );
}

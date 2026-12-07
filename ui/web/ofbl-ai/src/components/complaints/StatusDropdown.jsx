import { useState, useRef, useEffect } from 'react';
import { ChevronDownIcon } from '@heroicons/react/20/solid';
import { getStatusColor, formatStatus } from '../../utils/localityUtils';

const STATUS_OPTIONS = [
  { value: 'pending', label: 'Pending' },
  { value: 'in_progress', label: 'In Progress' },
  { value: 'completed', label: 'Completed' },
  { value: 'invalid', label: 'Invalid' },
  { value: 'moved_to_janasunani', label: 'Moved to Janasunani' },
];

export default function StatusDropdown({ complaint, onStatusChange, onTokenPrompt, loading = false }) {
  const [open, setOpen] = useState(false);
  const ref = useRef(null);

  useEffect(() => {
    const handleClickOutside = (e) => {
      if (ref.current && !ref.current.contains(e.target)) {
        setOpen(false);
      }
    };
    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, []);

  const handleSelect = (e, newStatus) => {
    e.stopPropagation();
    setOpen(false);

    if (newStatus === complaint.status) return;

    if (newStatus === 'moved_to_janasunani' && !complaint.janasunani_token_number) {
      // Prompt for token first
      onTokenPrompt(complaint, newStatus);
    } else {
      onStatusChange(complaint.id, newStatus);
    }
  };

  return (
    <div ref={ref} className="relative inline-block" onClick={(e) => e.stopPropagation()}>
      <button
        type="button"
        disabled={loading}
        onClick={(e) => { e.stopPropagation(); setOpen(!open); }}
        className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-medium ${getStatusColor(complaint.status)} hover:opacity-80 cursor-pointer transition-opacity disabled:opacity-50`}
      >
        {loading ? (
          <span>Updating...</span>
        ) : (
          <>
            {formatStatus(complaint.status)}
            <ChevronDownIcon className="h-3 w-3" />
          </>
        )}
      </button>

      {open && !loading && (
        <div className="absolute z-20 mt-1 w-44 rounded-md bg-white shadow-lg ring-1 ring-black ring-opacity-5 left-0">
          <div className="py-1">
            {STATUS_OPTIONS.map((option) => (
              <button
                key={option.value}
                type="button"
                onClick={(e) => handleSelect(e, option.value)}
                className={`w-full text-left px-4 py-2 text-xs hover:bg-gray-50 flex items-center gap-2 ${option.value === complaint.status ? 'font-semibold' : ''}`}
              >
                <span className={`inline-flex items-center rounded-full px-2 py-0.5 text-xs font-medium ${getStatusColor(option.value)}`}>
                  {option.label}
                </span>
              </button>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

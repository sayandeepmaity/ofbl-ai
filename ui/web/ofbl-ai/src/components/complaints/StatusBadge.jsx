import { getStatusColor, formatStatus } from '../../utils/localityUtils';

export default function StatusBadge({ status, onClick, clickable = false }) {
  const colorClasses = getStatusColor(status);

  if (clickable) {
    return (
      <button
        type="button"
        onClick={onClick}
        className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium ${colorClasses} hover:opacity-80 cursor-pointer transition-opacity`}
      >
        {formatStatus(status)}
      </button>
    );
  }

  return (
    <span className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium ${colorClasses}`}>
      {formatStatus(status)}
    </span>
  );
}

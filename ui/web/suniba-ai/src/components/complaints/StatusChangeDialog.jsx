import { useState } from 'react';
import Modal from '../common/Modal';
import { formatStatus, getStatusColor } from '../../utils/localityUtils';

const STATUSES = ['pending', 'in_progress', 'completed', 'invalid', 'moved_to_janasunani'];

export default function StatusChangeDialog({
  isOpen,
  onClose,
  currentStatus,
  onStatusChange,
  loading = false,
}) {
  const [selectedStatus, setSelectedStatus] = useState(currentStatus);

  const handleSave = () => {
    if (selectedStatus !== currentStatus) {
      onStatusChange(selectedStatus);
    } else {
      onClose();
    }
  };

  return (
    <Modal isOpen={isOpen} onClose={onClose} title="Update Complaint Status" size="sm">
      <div className="space-y-4">
        <p className="text-sm text-gray-500">
          Select a new status for this complaint:
        </p>
        <div className="space-y-2">
          {STATUSES.map((status) => (
            <label
              key={status}
              className={`flex items-center p-3 rounded-lg border cursor-pointer transition-colors ${
                selectedStatus === status
                  ? 'border-primary-500 bg-primary-50'
                  : 'border-gray-200 hover:bg-gray-50'
              }`}
            >
              <input
                type="radio"
                name="status"
                value={status}
                checked={selectedStatus === status}
                onChange={(e) => setSelectedStatus(e.target.value)}
                className="sr-only"
              />
              <span className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium ${getStatusColor(status)}`}>
                {formatStatus(status)}
              </span>
              {status === currentStatus && (
                <span className="ml-auto text-xs text-gray-400">(current)</span>
              )}
            </label>
          ))}
        </div>
        <div className="flex justify-end gap-3 pt-4">
          <button
            type="button"
            onClick={onClose}
            disabled={loading}
            className="btn-secondary"
          >
            Cancel
          </button>
          <button
            type="button"
            onClick={handleSave}
            disabled={loading || selectedStatus === currentStatus}
            className="btn-primary"
          >
            {loading ? 'Saving...' : 'Update Status'}
          </button>
        </div>
      </div>
    </Modal>
  );
}

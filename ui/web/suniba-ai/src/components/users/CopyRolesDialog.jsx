import { useState } from 'react';
import Modal from '../common/Modal';
import Select from '../common/Select';

export default function CopyRolesDialog({
  isOpen,
  onClose,
  targetUser,
  users,
  onCopy,
  loading = false,
}) {
  const [sourceUserId, setSourceUserId] = useState('');

  const userOptions = [
    { value: '', label: 'Select a user...' },
    ...users
      .filter(u => u.id !== targetUser?.id)
      .map(u => ({
        value: u.id.toString(),
        label: `${u.username} (${u.first_name || ''} ${u.last_name || ''})`.trim(),
      })),
  ];

  const handleCopy = async () => {
    if (!sourceUserId) return;
    await onCopy(parseInt(sourceUserId));
    setSourceUserId('');
    onClose();
  };

  return (
    <Modal
      isOpen={isOpen}
      onClose={onClose}
      title={`Copy Roles to ${targetUser?.username}`}
      size="sm"
    >
      <div className="space-y-4">
        <p className="text-sm text-gray-600">
          Select a user to copy roles from. All roles (including locality restrictions) will be copied to {targetUser?.username}.
        </p>

        <Select
          label="Copy roles from"
          value={sourceUserId}
          onChange={setSourceUserId}
          options={userOptions}
          disabled={loading}
        />

        <div className="flex justify-end gap-3 pt-4">
          <button type="button" onClick={onClose} className="btn-secondary" disabled={loading}>
            Cancel
          </button>
          <button
            type="button"
            onClick={handleCopy}
            className="btn-primary"
            disabled={!sourceUserId || loading}
          >
            {loading ? 'Copying...' : 'Copy Roles'}
          </button>
        </div>
      </div>
    </Modal>
  );
}

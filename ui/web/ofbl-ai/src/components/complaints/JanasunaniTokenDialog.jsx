import { useState, useEffect } from 'react';
import Modal from '../common/Modal';

export default function JanasunaniTokenDialog({
  isOpen,
  onClose,
  currentToken,
  onSave,
  required = false,
  loading = false,
}) {
  const [token, setToken] = useState('');
  const [error, setError] = useState('');

  useEffect(() => {
    if (isOpen) {
      setToken(currentToken || '');
      setError('');
    }
  }, [isOpen, currentToken]);

  const handleSave = () => {
    if (required && !token.trim()) {
      setError('Token number is required');
      return;
    }
    onSave(token.trim());
  };

  const handleKeyDown = (e) => {
    if (e.key === 'Enter') handleSave();
    if (e.key === 'Escape') onClose();
  };

  return (
    <Modal isOpen={isOpen} onClose={onClose} title="Janasunani Token Number">
      <div className="space-y-4">
        {required && (
          <p className="text-sm text-amber-600 bg-amber-50 border border-amber-200 rounded px-3 py-2">
            A token number is required to move this complaint to Janasunani.
          </p>
        )}
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1">
            Token Number {required && <span className="text-red-500">*</span>}
          </label>
          <input
            type="text"
            value={token}
            onChange={(e) => { setToken(e.target.value); setError(''); }}
            onKeyDown={handleKeyDown}
            placeholder="Enter Janasunani token number"
            className="block w-full rounded-md border border-gray-300 px-3 py-2 text-sm focus:border-primary-500 focus:outline-none focus:ring-1 focus:ring-primary-500"
            autoFocus
          />
          {error && <p className="mt-1 text-xs text-red-600">{error}</p>}
        </div>
        <div className="flex justify-end gap-3 pt-2">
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
            disabled={loading}
            className="btn-primary"
          >
            {loading ? 'Saving...' : 'Save Token'}
          </button>
        </div>
      </div>
    </Modal>
  );
}

import { useState } from 'react';
import { PencilIcon } from '@heroicons/react/20/solid';
import CopyButton from '../common/CopyButton';
import JanasunaniTokenDialog from './JanasunaniTokenDialog';

export default function JanasunaniTokenCell({ complaint, onTokenChange }) {
  const [dialogOpen, setDialogOpen] = useState(false);
  const [loading, setLoading] = useState(false);

  const token = complaint.janasunani_token_number;
  const isJanasunani = complaint.status === 'moved_to_janasunani';

  const handleSave = async (newToken) => {
    setLoading(true);
    try {
      await onTokenChange(complaint.id, newToken);
      setDialogOpen(false);
    } catch {
      // error handled by parent
    } finally {
      setLoading(false);
    }
  };

  return (
    <>
      <div className="flex items-center gap-1 min-w-[120px]">
        {token ? (
          <>
            <span className="text-xs text-gray-700 truncate max-w-[100px]" title={token}>{token}</span>
            <CopyButton text={token} size="xs" label="token" />
            <button
              type="button"
              onClick={(e) => { e.stopPropagation(); setDialogOpen(true); }}
              className="text-gray-400 hover:text-gray-600 flex-shrink-0"
              title="Edit token"
            >
              <PencilIcon className="h-3 w-3" />
            </button>
          </>
        ) : isJanasunani ? (
          <button
            type="button"
            onClick={(e) => { e.stopPropagation(); setDialogOpen(true); }}
            className="text-xs text-red-600 font-medium hover:text-red-800"
          >
            Required
          </button>
        ) : (
          <button
            type="button"
            onClick={(e) => { e.stopPropagation(); setDialogOpen(true); }}
            className="text-xs text-gray-400 hover:text-gray-600"
          >
            Add token
          </button>
        )}
      </div>

      <JanasunaniTokenDialog
        isOpen={dialogOpen}
        onClose={() => setDialogOpen(false)}
        currentToken={token}
        onSave={handleSave}
        required={isJanasunani && !token}
        loading={loading}
      />
    </>
  );
}

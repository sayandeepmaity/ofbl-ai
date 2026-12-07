import { useState, useEffect } from 'react';
import { CheckIcon, PencilIcon } from '@heroicons/react/20/solid';

export default function NotesEditor({ notes, onSave, loading = false }) {
  const [isEditing, setIsEditing] = useState(false);
  const [editedNotes, setEditedNotes] = useState(notes || '');

  useEffect(() => {
    setEditedNotes(notes || '');
  }, [notes]);

  const handleSave = async () => {
    if (editedNotes !== notes) {
      await onSave(editedNotes);
    }
    setIsEditing(false);
  };

  const handleCancel = () => {
    setEditedNotes(notes || '');
    setIsEditing(false);
  };

  if (isEditing) {
    return (
      <div className="space-y-3">
        <textarea
          value={editedNotes}
          onChange={(e) => setEditedNotes(e.target.value)}
          rows={4}
          className="input-field"
          placeholder="Add notes about this complaint..."
        />
        <div className="flex gap-2">
          <button
            type="button"
            onClick={handleSave}
            disabled={loading}
            className="btn-primary flex items-center"
          >
            <CheckIcon className="h-4 w-4 mr-1" />
            {loading ? 'Saving...' : 'Save'}
          </button>
          <button
            type="button"
            onClick={handleCancel}
            disabled={loading}
            className="btn-secondary"
          >
            Cancel
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="group relative">
      {notes ? (
        <div className="prose prose-sm max-w-none">
          <p className="whitespace-pre-wrap text-gray-700">{notes}</p>
        </div>
      ) : (
        <p className="text-sm text-gray-500 italic">No notes added yet.</p>
      )}
      <button
        type="button"
        onClick={() => setIsEditing(true)}
        className="mt-2 text-sm text-primary-600 hover:text-primary-500 flex items-center"
      >
        <PencilIcon className="h-4 w-4 mr-1" />
        {notes ? 'Edit notes' : 'Add notes'}
      </button>
    </div>
  );
}

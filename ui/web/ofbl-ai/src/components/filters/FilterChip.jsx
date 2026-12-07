import { XMarkIcon } from '@heroicons/react/20/solid';

export default function FilterChip({ label, onRemove }) {
  return (
    <span className="inline-flex items-center gap-x-1 rounded-full bg-primary-100 px-3 py-1 text-sm font-medium text-primary-700">
      {label}
      <button
        type="button"
        onClick={onRemove}
        className="group relative -mr-1 h-4 w-4 rounded-full hover:bg-primary-200"
      >
        <span className="sr-only">Remove</span>
        <XMarkIcon className="h-4 w-4" />
      </button>
    </span>
  );
}

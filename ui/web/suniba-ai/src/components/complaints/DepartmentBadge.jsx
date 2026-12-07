import CopyButton from '../common/CopyButton';

export default function DepartmentBadge({ department }) {
  if (!department) return <span className="text-gray-400 text-xs">-</span>;

  return (
    <div className="flex items-center gap-1">
      <span className="inline-flex items-center rounded-full px-2 py-0.5 text-xs font-medium bg-blue-100 text-blue-800 max-w-[140px] truncate" title={department}>
        {department}
      </span>
      <CopyButton text={department} size="xs" label="department" />
    </div>
  );
}

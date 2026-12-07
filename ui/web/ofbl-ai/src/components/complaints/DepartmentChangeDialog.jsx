import { useState } from 'react';
import Modal from '../common/Modal';
import Spinner from '../common/Spinner';
import { useDepartments } from '../../hooks/useDepartments';

export default function DepartmentChangeDialog({
  isOpen,
  onClose,
  currentDepartment,
  onDepartmentChange,
  loading = false,
}) {
  const [selectedDepartment, setSelectedDepartment] = useState(currentDepartment);
  const [searchQuery, setSearchQuery] = useState('');
  const { departments, loading: deptLoading } = useDepartments();

  const handleSave = () => {
    if (selectedDepartment !== currentDepartment) {
      onDepartmentChange(selectedDepartment);
    } else {
      onClose();
    }
  };

  const filteredDepartments = departments.filter((dept) =>
    dept.name.toLowerCase().includes(searchQuery.toLowerCase())
  );

  return (
    <Modal isOpen={isOpen} onClose={onClose} title="Update Department" size="md">
      <div className="space-y-4">
        <p className="text-sm text-gray-500">
          Select a new department for this complaint:
        </p>

        <input
          type="text"
          placeholder="Search departments..."
          value={searchQuery}
          onChange={(e) => setSearchQuery(e.target.value)}
          className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-primary-500"
        />

        {deptLoading ? (
          <div className="py-8 flex justify-center">
            <Spinner />
          </div>
        ) : (
          <div className="max-h-96 overflow-y-auto space-y-2 border border-gray-200 rounded-lg p-3">
            {filteredDepartments.length === 0 ? (
              <p className="text-sm text-gray-500 text-center py-4">
                No departments match your search
              </p>
            ) : (
              filteredDepartments.map((dept) => (
                <label
                  key={dept.name}
                  className={`flex items-center p-3 rounded-lg border cursor-pointer transition-colors ${
                    selectedDepartment === dept.name
                      ? 'border-primary-500 bg-primary-50'
                      : 'border-gray-200 hover:bg-gray-50'
                  }`}
                >
                  <input
                    type="radio"
                    name="department"
                    value={dept.name}
                    checked={selectedDepartment === dept.name}
                    onChange={(e) => setSelectedDepartment(e.target.value)}
                    className="sr-only"
                  />
                  <span className="text-sm font-medium text-gray-900">
                    {dept.name}
                  </span>
                  {dept.name === currentDepartment && (
                    <span className="ml-auto text-xs text-gray-400">(current)</span>
                  )}
                </label>
              ))
            )}
          </div>
        )}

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
            disabled={loading || selectedDepartment === currentDepartment}
            className="btn-primary"
          >
            {loading ? 'Updating...' : 'Update Department'}
          </button>
        </div>
      </div>
    </Modal>
  );
}

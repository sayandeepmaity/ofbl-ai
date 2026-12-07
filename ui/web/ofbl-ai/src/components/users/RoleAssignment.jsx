import { useState, useEffect } from 'react';
import { PlusIcon, TrashIcon } from '@heroicons/react/20/solid';
import Modal from '../common/Modal';
import Select from '../common/Select';

export default function RoleAssignment({
  isOpen,
  onClose,
  user,
  roles,
  localityData,
  userRoles,
  onAssignRole,
  onRemoveRole,
  loading = false,
}) {
  const [selectedRole, setSelectedRole] = useState('');
  const [selectedBlock, setSelectedBlock] = useState('');
  const [selectedGP, setSelectedGP] = useState('');
  const [selectedVillage, setSelectedVillage] = useState('');
  const [assigning, setAssigning] = useState(false);
  const [removingId, setRemovingId] = useState(null);

  // Reset selections when modal opens
  useEffect(() => {
    if (isOpen) {
      setSelectedRole('');
      setSelectedBlock('');
      setSelectedGP('');
      setSelectedVillage('');
    }
  }, [isOpen]);

  // Reset locality when role changes
  useEffect(() => {
    setSelectedBlock('');
    setSelectedGP('');
    setSelectedVillage('');
  }, [selectedRole]);

  // Reset GP and Village when block changes
  useEffect(() => {
    setSelectedGP('');
    setSelectedVillage('');
  }, [selectedBlock]);

  // Reset Village when GP changes
  useEffect(() => {
    setSelectedVillage('');
  }, [selectedGP]);

  const roleOptions = [
    { value: '', label: 'Select a role...' },
    ...roles.map(r => ({ value: r.id.toString(), label: r.name })),
  ];

  const selectedRoleObj = roles.find(r => r.id.toString() === selectedRole);
  const isDepartmental = selectedRoleObj?.is_departmental;

  const blockOptions = [
    { value: '', label: 'All blocks (no restriction)' },
    ...(localityData?.blocks?.map(b => ({ value: b.name, label: b.name })) || []),
  ];

  const selectedBlockObj = localityData?.blocks?.find(b => b.name === selectedBlock);
  const gpOptions = [
    { value: '', label: 'All GPs' },
    ...(selectedBlockObj?.GPs?.map(g => ({ value: g.name, label: g.name })) || []),
  ];

  const selectedGPObj = selectedBlockObj?.GPs?.find(g => g.name === selectedGP);
  const villageOptions = [
    { value: '', label: 'All villages' },
    ...(selectedGPObj?.villages?.map(v => ({ value: v.name, label: v.name })) || []),
  ];

  const handleAssign = async () => {
    if (!selectedRole) return;

    setAssigning(true);
    try {
      await onAssignRole({
        user: user.id,
        role: parseInt(selectedRole),
        block: selectedBlock || null,
        gp: selectedGP || null,
        village: selectedVillage || null,
      });
      // Reset form
      setSelectedRole('');
      setSelectedBlock('');
      setSelectedGP('');
      setSelectedVillage('');
    } finally {
      setAssigning(false);
    }
  };

  const handleRemove = async (userRoleId) => {
    setRemovingId(userRoleId);
    try {
      await onRemoveRole(userRoleId);
    } finally {
      setRemovingId(null);
    }
  };

  const formatLocality = (role) => {
    if (!role.block) return 'All localities';
    let loc = role.block;
    if (role.gp) {
      loc += ` > ${role.gp}`;
      if (role.village) {
        loc += ` > ${role.village}`;
      }
    }
    return loc;
  };

  return (
    <Modal
      isOpen={isOpen}
      onClose={onClose}
      title={`Manage Roles - ${user?.username}`}
      size="lg"
    >
      <div className="space-y-6">
        {/* Current roles */}
        <div>
          <h4 className="text-sm font-medium text-gray-700 mb-3">Current Roles</h4>
          {userRoles && userRoles.length > 0 ? (
            <div className="space-y-2">
              {userRoles.map(ur => (
                <div
                  key={ur.id}
                  className="flex items-center justify-between bg-gray-50 rounded-lg p-3"
                >
                  <div>
                    <span className="font-medium text-gray-900">{ur.role_name}</span>
                    {ur.is_departmental && (
                      <span className="ml-2 text-xs text-gray-500">
                        ({formatLocality(ur)})
                      </span>
                    )}
                  </div>
                  <button
                    type="button"
                    onClick={() => handleRemove(ur.id)}
                    disabled={removingId === ur.id}
                    className="text-red-600 hover:text-red-800 disabled:opacity-50"
                  >
                    <TrashIcon className="h-5 w-5" />
                  </button>
                </div>
              ))}
            </div>
          ) : (
            <p className="text-sm text-gray-500">No roles assigned.</p>
          )}
        </div>

        {/* Add new role */}
        <div className="border-t border-gray-200 pt-4">
          <h4 className="text-sm font-medium text-gray-700 mb-3">Assign New Role</h4>
          <div className="space-y-4">
            <Select
              label="Role"
              value={selectedRole}
              onChange={setSelectedRole}
              options={roleOptions}
              disabled={loading}
            />

            {isDepartmental && selectedRole && (
              <div className="bg-gray-50 rounded-lg p-4 space-y-3">
                <p className="text-xs text-gray-500">
                  Optionally restrict this role to specific localities:
                </p>
                <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                  <Select
                    label="Block"
                    value={selectedBlock}
                    onChange={setSelectedBlock}
                    options={blockOptions}
                    disabled={loading}
                  />
                  <Select
                    label="Gram Panchayat"
                    value={selectedGP}
                    onChange={setSelectedGP}
                    options={gpOptions}
                    disabled={loading || !selectedBlock}
                  />
                  <Select
                    label="Village"
                    value={selectedVillage}
                    onChange={setSelectedVillage}
                    options={villageOptions}
                    disabled={loading || !selectedGP}
                  />
                </div>
              </div>
            )}

            <button
              type="button"
              onClick={handleAssign}
              disabled={!selectedRole || assigning || loading}
              className="btn-primary flex items-center"
            >
              <PlusIcon className="h-4 w-4 mr-1" />
              {assigning ? 'Assigning...' : 'Assign Role'}
            </button>
          </div>
        </div>

        <div className="flex justify-end pt-4 border-t border-gray-200">
          <button type="button" onClick={onClose} className="btn-secondary">
            Close
          </button>
        </div>
      </div>
    </Modal>
  );
}

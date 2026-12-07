import { useState, useEffect, useCallback } from 'react';
import { Navigate } from 'react-router-dom';
import {
  PlusIcon,
  PencilIcon,
  TrashIcon,
  ShieldCheckIcon,
  DocumentDuplicateIcon,
} from '@heroicons/react/20/solid';
import { useAuth } from '../contexts/AuthContext';
import { api } from '../api/client';
import Spinner from '../components/common/Spinner';
import UserForm from '../components/users/UserForm';
import RoleAssignment from '../components/users/RoleAssignment';
import CopyRolesDialog from '../components/users/CopyRolesDialog';

export default function UserManagementPage() {
  const { canManageUsers } = useAuth();
  const [users, setUsers] = useState([]);
  const [roles, setRoles] = useState([]);
  const [localityData, setLocalityData] = useState(null);
  const [loading, setLoading] = useState(true);

  // Modal states
  const [userFormOpen, setUserFormOpen] = useState(false);
  const [editingUser, setEditingUser] = useState(null);
  const [roleAssignmentOpen, setRoleAssignmentOpen] = useState(false);
  const [selectedUserForRoles, setSelectedUserForRoles] = useState(null);
  const [selectedUserRoles, setSelectedUserRoles] = useState([]);
  const [copyRolesOpen, setCopyRolesOpen] = useState(false);
  const [selectedUserForCopy, setSelectedUserForCopy] = useState(null);

  // Action loading states
  const [saving, setSaving] = useState(false);
  const [deletingId, setDeletingId] = useState(null);

  // Check permissions
  if (!canManageUsers()) {
    return <Navigate to="/complaints" replace />;
  }

  const fetchData = useCallback(async () => {
    setLoading(true);
    try {
      const [usersRes, rolesRes, localityRes] = await Promise.all([
        api.getUsers(),
        api.getRoles(),
        api.getLocalities(),
      ]);
      setUsers(usersRes.data);
      setRoles(rolesRes.data);
      setLocalityData(localityRes.data);
    } catch (error) {
      console.error('Failed to fetch data:', error);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchData();
  }, [fetchData]);

  const handleCreateUser = () => {
    setEditingUser(null);
    setUserFormOpen(true);
  };

  const handleEditUser = (user) => {
    setEditingUser(user);
    setUserFormOpen(true);
  };

  const handleSaveUser = async (data) => {
    setSaving(true);
    try {
      const { role_id, ...userData } = data;

      if (editingUser) {
        await api.updateUser(editingUser.id, userData);
      } else {
        const response = await api.createUser(userData);

        // If a role was selected, assign it to the newly created user
        if (role_id && response.data?.id) {
          try {
            await api.assignRole({
              user_id: response.data.id,
              role_id: parseInt(role_id, 10),
            });
          } catch (roleError) {
            console.error('Failed to assign role:', roleError);
            // User was created successfully, but role assignment failed
            // Continue anyway and let user know they can assign role manually
          }
        }
      }
      await fetchData();
      setUserFormOpen(false);
      setEditingUser(null);
    } catch (error) {
      console.error('Failed to save user:', error);
      alert(error.response?.data?.detail || 'Failed to save user. Please try again.');
    } finally {
      setSaving(false);
    }
  };

  const handleDeleteUser = async (user) => {
    if (!confirm(`Are you sure you want to delete user "${user.username}"? This action cannot be undone.`)) {
      return;
    }

    setDeletingId(user.id);
    try {
      await api.deleteUser(user.id);
      await fetchData();
    } catch (error) {
      console.error('Failed to delete user:', error);
      alert(error.response?.data?.detail || 'Failed to delete user.');
    } finally {
      setDeletingId(null);
    }
  };

  const handleManageRoles = async (user) => {
    setSelectedUserForRoles(user);
    try {
      const response = await api.getUserRoles(user.id);
      setSelectedUserRoles(response.data);
    } catch (error) {
      console.error('Failed to fetch user roles:', error);
      setSelectedUserRoles([]);
    }
    setRoleAssignmentOpen(true);
  };

  const handleAssignRole = async (data) => {
    try {
      await api.assignRole(data);
      // Refresh user roles
      const response = await api.getUserRoles(selectedUserForRoles.id);
      setSelectedUserRoles(response.data);
      // Refresh users list to update role counts
      await fetchData();
    } catch (error) {
      console.error('Failed to assign role:', error);
      alert(error.response?.data?.detail || 'Failed to assign role.');
    }
  };

  const handleRemoveRole = async (userRoleId) => {
    try {
      await api.removeRole(userRoleId);
      // Refresh user roles
      const response = await api.getUserRoles(selectedUserForRoles.id);
      setSelectedUserRoles(response.data);
      // Refresh users list
      await fetchData();
    } catch (error) {
      console.error('Failed to remove role:', error);
      alert('Failed to remove role.');
    }
  };

  const handleCopyRoles = (user) => {
    setSelectedUserForCopy(user);
    setCopyRolesOpen(true);
  };

  const handleCopyRolesSubmit = async (sourceUserId) => {
    try {
      await api.copyRoles(selectedUserForCopy.id, sourceUserId);
      await fetchData();
      alert('Roles copied successfully!');
    } catch (error) {
      console.error('Failed to copy roles:', error);
      alert('Failed to copy roles.');
    }
  };

  if (loading) {
    return (
      <div className="py-12">
        <Spinner size="lg" className="mx-auto" />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-semibold text-gray-900">User Management</h1>
        <button onClick={handleCreateUser} className="btn-primary flex items-center">
          <PlusIcon className="h-4 w-4 mr-1" />
          Create User
        </button>
      </div>

      {/* Users table */}
      <div className="bg-white shadow rounded-lg overflow-hidden">
        <div className="overflow-x-auto">
          <table className="min-w-full divide-y divide-gray-200">
            <thead className="bg-gray-50">
              <tr>
                <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                  User
                </th>
                <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                  Contact
                </th>
                <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                  Roles
                </th>
                <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                  Status
                </th>
                <th className="px-6 py-3 text-right text-xs font-medium text-gray-500 uppercase tracking-wider">
                  Actions
                </th>
              </tr>
            </thead>
            <tbody className="bg-white divide-y divide-gray-200">
              {users.map((user) => (
                <tr key={user.id} className="hover:bg-gray-50">
                  <td className="px-6 py-4 whitespace-nowrap">
                    <div>
                      <div className="text-sm font-medium text-gray-900">
                        {user.first_name || user.last_name
                          ? `${user.first_name} ${user.last_name}`.trim()
                          : user.username}
                      </div>
                      <div className="text-sm text-gray-500">@{user.username}</div>
                    </div>
                  </td>
                  <td className="px-6 py-4 whitespace-nowrap">
                    <div className="text-sm text-gray-900">{user.email || '-'}</div>
                    <div className="text-sm text-gray-500">{user.phone_number || '-'}</div>
                  </td>
                  <td className="px-6 py-4">
                    <div className="flex flex-wrap gap-1 max-w-xs">
                      {user.roles?.slice(0, 3).map((role, idx) => (
                        <span
                          key={idx}
                          className={`inline-flex items-center rounded-full px-2 py-0.5 text-xs font-medium ${
                            role.is_departmental
                              ? 'bg-blue-100 text-blue-800'
                              : 'bg-purple-100 text-purple-800'
                          }`}
                        >
                          {role.name.length > 20 ? role.name.substring(0, 20) + '...' : role.name}
                        </span>
                      ))}
                      {user.roles?.length > 3 && (
                        <span className="text-xs text-gray-500">
                          +{user.roles.length - 3} more
                        </span>
                      )}
                      {(!user.roles || user.roles.length === 0) && (
                        <span className="text-xs text-gray-400">No roles</span>
                      )}
                    </div>
                  </td>
                  <td className="px-6 py-4 whitespace-nowrap">
                    <span
                      className={`inline-flex items-center rounded-full px-2 py-0.5 text-xs font-medium ${
                        user.is_active
                          ? 'bg-green-100 text-green-800'
                          : 'bg-red-100 text-red-800'
                      }`}
                    >
                      {user.is_active ? 'Active' : 'Inactive'}
                    </span>
                  </td>
                  <td className="px-6 py-4 whitespace-nowrap text-right text-sm font-medium">
                    <div className="flex justify-end gap-2">
                      <button
                        onClick={() => handleManageRoles(user)}
                        className="text-primary-600 hover:text-primary-900"
                        title="Manage Roles"
                      >
                        <ShieldCheckIcon className="h-5 w-5" />
                      </button>
                      <button
                        onClick={() => handleCopyRoles(user)}
                        className="text-gray-600 hover:text-gray-900"
                        title="Copy Roles"
                      >
                        <DocumentDuplicateIcon className="h-5 w-5" />
                      </button>
                      <button
                        onClick={() => handleEditUser(user)}
                        className="text-gray-600 hover:text-gray-900"
                        title="Edit User"
                      >
                        <PencilIcon className="h-5 w-5" />
                      </button>
                      <button
                        onClick={() => handleDeleteUser(user)}
                        disabled={deletingId === user.id}
                        className="text-red-600 hover:text-red-900 disabled:opacity-50"
                        title="Delete User"
                      >
                        <TrashIcon className="h-5 w-5" />
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Modals */}
      <UserForm
        isOpen={userFormOpen}
        onClose={() => {
          setUserFormOpen(false);
          setEditingUser(null);
        }}
        onSave={handleSaveUser}
        user={editingUser}
        loading={saving}
        roles={roles}
      />

      <RoleAssignment
        isOpen={roleAssignmentOpen}
        onClose={() => {
          setRoleAssignmentOpen(false);
          setSelectedUserForRoles(null);
          setSelectedUserRoles([]);
        }}
        user={selectedUserForRoles}
        roles={roles}
        localityData={localityData}
        userRoles={selectedUserRoles}
        onAssignRole={handleAssignRole}
        onRemoveRole={handleRemoveRole}
      />

      <CopyRolesDialog
        isOpen={copyRolesOpen}
        onClose={() => {
          setCopyRolesOpen(false);
          setSelectedUserForCopy(null);
        }}
        targetUser={selectedUserForCopy}
        users={users}
        onCopy={handleCopyRolesSubmit}
      />
    </div>
  );
}

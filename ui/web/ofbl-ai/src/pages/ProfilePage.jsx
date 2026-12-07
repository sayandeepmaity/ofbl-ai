import { useAuth } from '../contexts/AuthContext';
import { UserCircleIcon, EnvelopeIcon, PhoneIcon, BriefcaseIcon } from '@heroicons/react/24/outline';

export default function ProfilePage() {
  const { user } = useAuth();

  if (!user) {
    return null;
  }

  const departmentalRoles = user.roles?.filter(r => r.is_departmental) || [];
  const specialRoles = user.roles?.filter(r => !r.is_departmental) || [];

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-semibold text-gray-900">Profile</h1>

      <div className="bg-white shadow rounded-lg overflow-hidden">
        {/* Profile header */}
        <div className="px-6 py-5 border-b border-gray-200 bg-gray-50">
          <div className="flex items-center">
            <UserCircleIcon className="h-16 w-16 text-gray-400" />
            <div className="ml-4">
              <h2 className="text-xl font-semibold text-gray-900">
                {user.name || user.username}
              </h2>
              <p className="text-sm text-gray-500">@{user.username}</p>
            </div>
          </div>
        </div>

        {/* Profile details */}
        <div className="px-6 py-5">
          <dl className="grid grid-cols-1 sm:grid-cols-2 gap-6">
            {user.email && (
              <div>
                <dt className="text-sm font-medium text-gray-500 flex items-center">
                  <EnvelopeIcon className="h-4 w-4 mr-1" />
                  Email
                </dt>
                <dd className="mt-1 text-sm text-gray-900">{user.email}</dd>
              </div>
            )}
            {user.phone_number && (
              <div>
                <dt className="text-sm font-medium text-gray-500 flex items-center">
                  <PhoneIcon className="h-4 w-4 mr-1" />
                  Phone Number
                </dt>
                <dd className="mt-1 text-sm text-gray-900">{user.phone_number}</dd>
              </div>
            )}
            {user.designation && (
              <div>
                <dt className="text-sm font-medium text-gray-500 flex items-center">
                  <BriefcaseIcon className="h-4 w-4 mr-1" />
                  Designation
                </dt>
                <dd className="mt-1 text-sm text-gray-900">{user.designation}</dd>
              </div>
            )}
          </dl>
        </div>
      </div>

      {/* Roles section */}
      <div className="bg-white shadow rounded-lg overflow-hidden">
        <div className="px-6 py-5 border-b border-gray-200">
          <h3 className="text-lg font-medium text-gray-900">Your Roles & Permissions</h3>
        </div>

        <div className="px-6 py-5 space-y-6">
          {/* Special roles */}
          {specialRoles.length > 0 && (
            <div>
              <h4 className="text-sm font-medium text-gray-700 mb-3">Special Permissions</h4>
              <div className="flex flex-wrap gap-2">
                {specialRoles.map(role => (
                  <span
                    key={role.id}
                    className="inline-flex items-center rounded-full bg-purple-100 px-3 py-1 text-sm font-medium text-purple-800"
                  >
                    {role.name === 'admin' && 'Administrator'}
                    {role.name === 'user_management' && 'User Management'}
                    {role.name === 'wordcloud_viewer' && 'Word Cloud Viewer'}
                    {role.name === 'ai_chat_viewer' && 'AI Chat Viewer'}
                    {!['admin', 'user_management', 'wordcloud_viewer', 'ai_chat_viewer'].includes(role.name) && role.name}
                  </span>
                ))}
              </div>
            </div>
          )}

          {/* Departmental roles */}
          {departmentalRoles.length > 0 && (
            <div>
              <h4 className="text-sm font-medium text-gray-700 mb-3">Department Access</h4>
              <div className="space-y-4">
                {departmentalRoles.map(role => (
                  <div key={role.id} className="border border-gray-200 rounded-lg p-4">
                    <h5 className="font-medium text-gray-900 mb-2">{role.name}</h5>
                    {role.localities && role.localities.length > 0 ? (
                      <div>
                        <p className="text-xs text-gray-500 mb-2">Locality restrictions:</p>
                        <div className="flex flex-wrap gap-2">
                          {role.localities.map((loc, idx) => (
                            <span
                              key={idx}
                              className="inline-flex items-center rounded bg-gray-100 px-2 py-1 text-xs text-gray-700"
                            >
                              {loc.block}
                              {loc.gp && ` > ${loc.gp}`}
                              {loc.village && ` > ${loc.village}`}
                              {!loc.gp && ' (All GPs)'}
                            </span>
                          ))}
                        </div>
                      </div>
                    ) : (
                      <p className="text-xs text-gray-500">Access to all localities</p>
                    )}
                  </div>
                ))}
              </div>
            </div>
          )}

          {departmentalRoles.length === 0 && specialRoles.length === 0 && (
            <p className="text-sm text-gray-500">No roles assigned. Contact an administrator.</p>
          )}
        </div>
      </div>
    </div>
  );
}

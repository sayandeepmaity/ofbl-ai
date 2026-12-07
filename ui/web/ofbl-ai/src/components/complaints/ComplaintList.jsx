import { Link } from "react-router-dom";
import { ChevronRightIcon } from "@heroicons/react/20/solid";
import StatusBadge from "./StatusBadge";
import { formatDate } from "../../utils/localityUtils";

export default function ComplaintList({ complaints, onStatusClick }) {
  if (complaints.length === 0) {
    return (
      <div className="text-center py-12">
        <p className="text-gray-500">No complaints found matching your filters.</p>
      </div>
    );
  }

  return (
    <div className="overflow-hidden bg-white shadow sm:rounded-lg">
      <ul className="divide-y divide-gray-200">
        {complaints.map((complaint) => (
          <li key={complaint.id}>
            <Link
              to={`/complaints/${complaint.id}`}
              className="block hover:bg-gray-50"
            >
              <div className="px-4 py-4 sm:px-6">
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-3">
                    <p className="truncate text-sm font-medium text-primary-600">
                      #{complaint.complaint_number}
                    </p>
                    <StatusBadge
                      status={complaint.status}
                      clickable
                      onClick={(e) => {
                        e.preventDefault();
                        e.stopPropagation();
                        onStatusClick(complaint);
                      }}
                    />
                  </div>
                  <div className="ml-2 flex flex-shrink-0">
                    <ChevronRightIcon className="h-5 w-5 text-gray-400" />
                  </div>
                </div>
                <div className="mt-2 sm:flex sm:justify-between">
                  <div className="sm:flex sm:gap-6">
                    <p className="flex items-center text-sm text-gray-500">
                      <span className="font-medium text-gray-900">
                        {complaint.name}
                      </span>
                    </p>
                    <p className="mt-2 flex items-center text-sm text-gray-500 sm:mt-0">
                      {complaint.user_phone_number}
                    </p>
                  </div>
                  <div className="mt-2 flex items-center text-sm text-gray-500 sm:mt-0">
                    <p>{formatDate(complaint.created_at)}</p>
                  </div>
                </div>
                {complaint.complaint_message && (
                  <p className="mt-2 text-sm text-gray-500 line-clamp-2">
                    {complaint.complaint_message}
                  </p>
                )}  
                <div className="mt-2 flex flex-wrap gap-2 text-xs text-gray-500">
                  <span className="inline-flex items-center rounded bg-gray-100 px-2 py-0.5">
                    {complaint.user_block}
                  </span>
                  {complaint.user_gp && (
                    <span className="inline-flex items-center rounded bg-gray-100 px-2 py-0.5">
                      {complaint.user_gp}
                    </span>
                  )}
                  {complaint.user_village && (
                    <span className="inline-flex items-center rounded bg-gray-100 px-2 py-0.5">
                      {complaint.user_village}
                    </span>
                  )}
                  <span className="inline-flex items-center rounded bg-blue-50 px-2 py-0.5 text-blue-700">
                    {complaint.department}
                  </span>
                </div>
              </div>
            </Link>
          </li>
        ))}
      </ul>
    </div>
  );
}

import { useState, useEffect } from "react";
import { useParams, useNavigate, Link } from "react-router-dom";
import {
  ArrowLeftIcon,
  PhoneIcon,
  MapPinIcon,
  CalendarIcon,
} from "@heroicons/react/24/outline";
import { api } from "../api/client";
import StatusBadge from "../components/complaints/StatusBadge";
import StatusChangeDialog from "../components/complaints/StatusChangeDialog";
import DepartmentChangeDialog from "../components/complaints/DepartmentChangeDialog";
import JanasunaniTokenDialog from "../components/complaints/JanasunaniTokenDialog";
import ImageGallery from "../components/complaints/ImageGallery";
import NotesEditor from "../components/complaints/NotesEditor";
import Spinner from "../components/common/Spinner";
import CopyButton from "../components/common/CopyButton";
import { formatDate, formatPhoneNumber } from "../utils/localityUtils";

export default function ComplaintDetailPage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const [complaint, setComplaint] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [statusDialog, setStatusDialog] = useState(false);
  const [statusLoading, setStatusLoading] = useState(false);
  const [notesLoading, setNotesLoading] = useState(false);
  const [departmentDialog, setDepartmentDialog] = useState(false);
  const [departmentLoading, setDepartmentLoading] = useState(false);
  const [tokenDialog, setTokenDialog] = useState(false);
  const [tokenLoading, setTokenLoading] = useState(false);
  const [pendingStatus, setPendingStatus] = useState(null);

  useEffect(() => {
    const fetchComplaint = async () => {
      try {
        const response = await api.getComplaint(id);
        setComplaint(response.data);
      } catch (err) {
        if (err.response?.status === 403) {
          setError("You don't have permission to view this complaint.");
        } else if (err.response?.status === 404) {
          setError("Complaint not found.");
        } else {
          setError("Failed to load complaint details.");
        }
      } finally {
        setLoading(false);
      }
    };
    fetchComplaint();
  }, [id]);

  const handleStatusChange = async (newStatus) => {
    if (newStatus === 'moved_to_janasunani' && !complaint.janasunani_token_number) {
      setPendingStatus(newStatus);
      setStatusDialog(false);
      setTokenDialog(true);
      return;
    }
    setStatusLoading(true);
    try {
      const response = await api.updateComplaintStatus(id, newStatus);
      setComplaint(response.data);
      setStatusDialog(false);
    } catch (err) {
      alert("Failed to update status. Please try again.");
    } finally {
      setStatusLoading(false);
    }
  };

  const handleTokenSave = async (token) => {
    setTokenLoading(true);
    try {
      // Save token first
      await api.updateComplaintJanasunaniToken(id, token);
      // Then update status if we have a pending status
      if (pendingStatus) {
        const response = await api.updateComplaintStatus(id, pendingStatus, token);
        setComplaint(response.data);
      } else {
        const response = await api.getComplaint(id);
        setComplaint(response.data);
      }
      setTokenDialog(false);
      setPendingStatus(null);
    } catch (err) {
      alert("Failed to save token. Please try again.");
    } finally {
      setTokenLoading(false);
    }
  };

  const handleNotesSave = async (notes) => {
    setNotesLoading(true);
    try {
      const response = await api.updateComplaintNotes(id, notes);
      setComplaint(response.data);
    } catch (err) {
      alert("Failed to save notes. Please try again.");
    } finally {
      setNotesLoading(false);
    }
  };

  const handleDepartmentChange = async (newDepartment) => {
    setDepartmentLoading(true);
    try {
      const response = await api.updateComplaintDepartment(id, newDepartment);
      setComplaint(response.data);
      setDepartmentDialog(false);
    } catch (err) {
      alert("Failed to update department. Please try again.");
    } finally {
      setDepartmentLoading(false);
    }
  };

  if (loading) {
    return (
      <div className="py-12">
        <Spinner size="lg" className="mx-auto" />
      </div>
    );
  }

  if (error) {
    return (
      <div className="text-center py-12">
        <p className="text-red-600 mb-4">{error}</p>
        <button onClick={() => navigate("/complaints")} className="btn-primary">
          Go back to complaints
        </button>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center gap-4">
        <Link
          to="/complaints"
          className="inline-flex items-center text-sm text-gray-500 hover:text-gray-700"
        >
          <ArrowLeftIcon className="h-4 w-4 mr-1" />
          Back to complaints
        </Link>
      </div>

      <div className="bg-white shadow rounded-lg overflow-hidden">
        {/* Complaint header */}
        <div className="px-6 py-5 border-b border-gray-200">
          <div className="flex items-center justify-between">
            <div>
              <h1 className="text-2xl font-semibold text-gray-900">
                Complaint #{complaint.complaint_number}
              </h1>
              <p className="mt-1 text-sm text-gray-500">
                Filed on {formatDate(complaint.created_at)}
              </p>
            </div>
          </div>
        </div>

        {/* Main content */}
        <div className="px-6 py-5 grid grid-cols-1 lg:grid-cols-3 gap-6">
          {/* Left column - Complaint details */}
          <div className="lg:col-span-2 space-y-6">
            {/* Complainant info */}
            <div>
              <h2 className="text-lg font-medium text-gray-900 mb-3">
                Complainant Information
              </h2>
              <dl className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <dt className="text-sm font-medium text-gray-500">Name</dt>
                  <dd className="mt-1 text-sm text-gray-900">
                    {complaint.name}
                  </dd>
                </div>
                <div>
                  <dt className="text-sm font-medium text-gray-500">
                    Phone Number
                  </dt>
                  <dd className="mt-1 text-sm text-gray-900 flex items-center">
                    <PhoneIcon className="h-4 w-4 mr-1 text-gray-400" />
                    <a
                      href={`tel:${complaint.user_phone_number}`}
                      className="text-primary-600 hover:text-primary-500"
                    >
                      {formatPhoneNumber(complaint.user_phone_number)}
                    </a>
                  </dd>
                </div>
                <div className="sm:col-span-2">
                  <dt className="text-sm font-medium text-gray-500">Address</dt>
                  <dd className="mt-1 text-sm text-gray-900">
                    {complaint.user_address}
                  </dd>
                </div>
              </dl>
            </div>

            {/* Location info */}
            <div>
              <h2 className="text-lg font-medium text-gray-900 mb-3">
                Location
              </h2>
              <div className="flex items-start gap-2">
                <MapPinIcon className="h-5 w-5 text-gray-400 flex-shrink-0 mt-0.5" />
                <div className="flex flex-wrap gap-2">
                  <span className="inline-flex items-center rounded bg-gray-100 px-2.5 py-0.5 text-sm font-medium text-gray-800">
                    {complaint.user_block}
                  </span>
                  {complaint.user_gp && (
                    <span className="inline-flex items-center rounded bg-gray-100 px-2.5 py-0.5 text-sm font-medium text-gray-800">
                      {complaint.user_gp}
                    </span>
                  )}
                  {complaint.user_village && (
                    <span className="inline-flex items-center rounded bg-gray-100 px-2.5 py-0.5 text-sm font-medium text-gray-800">
                      {complaint.user_village}
                    </span>
                  )}
                </div>
              </div>
            </div>

            {/* Complaint message */}
            <div>
              <h2 className="text-lg font-medium text-gray-900 mb-3">
                Complaint Details
              </h2>
              <div className="bg-gray-50 rounded-lg p-4">
                <p className="text-sm text-gray-700 whitespace-pre-wrap">
                  {complaint.complaint_message}
                </p>
              </div>
            </div>

            {/* Images */}
            <div>
              <h2 className="text-lg font-medium text-gray-900 mb-3">
                Attachments
              </h2>
              <ImageGallery images={complaint.media_items} /> 
            </div>
          </div>

          {/* Right column - Status and notes */}
          <div className="space-y-6">
            {/* Department */}
            <div
              className="bg-blue-50 rounded-lg p-4 cursor-pointer hover:bg-blue-100 transition-colors"
              onClick={() => setDepartmentDialog(true)}
            >
              <h3 className="text-sm font-medium text-blue-800 mb-1 flex items-center justify-between">
                Department
                <button
                  type="button"
                  className="text-blue-600 hover:text-blue-700 text-xs"
                >
                  Change
                </button>
              </h3>
              <p className="text-sm text-blue-900">{complaint.department}</p>
            </div>

            {/* Status info */}
            <div className="bg-gray-50 rounded-lg p-4">
              <h3 className="text-sm font-medium text-gray-700 mb-2">
                Status Information
              </h3>
              <dl className="space-y-2 text-sm">
                <div>
                  <dt className="text-gray-500">Current Status</dt>
                  <dd className="mt-1">
                    <StatusBadge
                      status={complaint.status}
                      clickable
                      onClick={() => setStatusDialog(true)}
                    />
                  </dd>
                </div>
                {complaint.status_updated_at && (
                  <>
                    <div>
                      <dt className="text-gray-500">Last Updated</dt>
                      <dd className="text-gray-900">
                        {formatDate(complaint.status_updated_at)}
                      </dd>
                    </div>
                    {complaint.status_updated_by_name && (
                      <div>
                        <dt className="text-gray-500">Updated By</dt>
                        <dd className="text-gray-900">
                          {complaint.status_updated_by_name}
                        </dd>
                      </div>
                    )}
                  </>
                )}
                <div>
                  <dt className="text-gray-500">Janasunani Token</dt>
                  <dd className="mt-1">
                    {complaint.janasunani_token_number ? (
                      <div className="flex items-center gap-2">
                        <span className="text-gray-900">{complaint.janasunani_token_number}</span>
                        <CopyButton text={complaint.janasunani_token_number} size="sm" label="token" />
                        <button
                          type="button"
                          onClick={() => { setPendingStatus(null); setTokenDialog(true); }}
                          className="text-xs text-primary-600 hover:text-primary-800"
                        >
                          Edit
                        </button>
                      </div>
                    ) : (
                      <button
                        type="button"
                        onClick={() => { setPendingStatus(null); setTokenDialog(true); }}
                        className="text-xs text-gray-400 hover:text-gray-600"
                      >
                        Add token
                      </button>
                    )}
                  </dd>
                </div>
              </dl>
            </div>

            {/* Notes */}
            <div className="bg-gray-50 rounded-lg p-4">
              <h3 className="text-sm font-medium text-gray-700 mb-2">Notes</h3>
              <NotesEditor
                notes={complaint.notes}
                onSave={handleNotesSave}
                loading={notesLoading}
              />
            </div>
          </div>
        </div>
      </div>

      <StatusChangeDialog
        isOpen={statusDialog}
        onClose={() => setStatusDialog(false)}
        currentStatus={complaint.status}
        onStatusChange={handleStatusChange}
        loading={statusLoading}
      />

      <DepartmentChangeDialog
        isOpen={departmentDialog}
        onClose={() => setDepartmentDialog(false)}
        currentDepartment={complaint.department}
        onDepartmentChange={handleDepartmentChange}
        loading={departmentLoading}
      />

      <JanasunaniTokenDialog
        isOpen={tokenDialog}
        onClose={() => { setTokenDialog(false); setPendingStatus(null); }}
        currentToken={complaint.janasunani_token_number}
        onSave={handleTokenSave}
        required={pendingStatus === 'moved_to_janasunani'}
        loading={tokenLoading}
      />
    </div>
  );
}

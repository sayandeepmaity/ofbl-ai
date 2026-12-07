import { useState, useEffect, useCallback } from 'react';
import { useSearchParams } from 'react-router-dom';
import { useAuth } from '../contexts/AuthContext';
import { api } from '../api/client';
import FilterPanel from '../components/filters/FilterPanel';
import ComplaintTable from '../components/complaints/ComplaintTable';
import Spinner from '../components/common/Spinner';
import { filtersToQueryParam, parseLocalitiesParam } from '../utils/localityUtils';

export default function ComplaintsPage() {
  const { user, isAdmin } = useAuth();
  const [searchParams, setSearchParams] = useSearchParams();

  // Read initial state from URL params
  const getInitialFilters = () => ({
    localities: parseLocalitiesParam(searchParams.get('localities')),
    status: searchParams.get('status') || '',
    department: searchParams.get('department') || '',
    search: searchParams.get('search') || '',
    created_after: searchParams.get('created_after') || '',
    created_before: searchParams.get('created_before') || '',
  });

  const getInitialPage = () => parseInt(searchParams.get('page') || '1', 10);

  const [complaints, setComplaints] = useState([]);
  const [localityData, setLocalityData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [exporting, setExporting] = useState(false);
  const [pagination, setPagination] = useState({
    page: getInitialPage(),
    pageSize: 20,
    totalPages: 1,
    count: 0,
  });
  const [currentFilters, setCurrentFilters] = useState(getInitialFilters);

  // Update URL params when filters or page change
  const updateUrlParams = useCallback((filters, page) => {
    const params = new URLSearchParams();
    if (page > 1) params.set('page', page.toString());
    if (filters.status) params.set('status', filters.status);
    if (filters.department) params.set('department', filters.department);
    if (filters.search) params.set('search', filters.search);
    if (filters.created_after) params.set('created_after', filters.created_after);
    if (filters.created_before) params.set('created_before', filters.created_before);
    if (filters.localities.length > 0) {
      params.set('localities', filtersToQueryParam(filters.localities));
    }
    setSearchParams(params, { replace: true });
  }, [setSearchParams]);

  // Fetch locality data on mount
  useEffect(() => {
    const fetchLocalityData = async () => {
      try {
        const response = await api.getLocalities();
        setLocalityData(response.data);
      } catch (error) {
        console.error('Failed to fetch locality data:', error);
      }
    };
    fetchLocalityData();
  }, []);

  // Fetch complaints
  const fetchComplaints = useCallback(async (filters = currentFilters, page = 1) => {
    setLoading(true);
    try {
      const params = {
        page,
        page_size: pagination.pageSize,
      };

      if (filters.localities.length > 0) {
        params.localities = filtersToQueryParam(filters.localities);
      }
      if (filters.status) params.status = filters.status;
      if (filters.department) params.department = filters.department;
      if (filters.search) params.search = filters.search;
      if (filters.created_after) params.created_after = filters.created_after;
      if (filters.created_before) params.created_before = filters.created_before;

      const response = await api.getComplaints(params);
      setComplaints(response.data.results);
      setPagination({
        page: response.data.page,
        pageSize: response.data.page_size,
        totalPages: response.data.total_pages,
        count: response.data.count,
      });
    } catch (error) {
      console.error('Failed to fetch complaints:', error);
    } finally {
      setLoading(false);
    }
  }, [currentFilters, pagination.pageSize]);

  // Initial fetch with URL params
  useEffect(() => {
    const initialFilters = getInitialFilters();
    const initialPage = getInitialPage();
    fetchComplaints(initialFilters, initialPage);
  }, []);

  const handleApplyFilter = (filters) => {
    setCurrentFilters(filters);
    fetchComplaints(filters, 1);
    updateUrlParams(filters, 1);
  };

  const handleExport = async (filters) => {
    setExporting(true);
    try {
      const params = {};
      if (filters.localities.length > 0) {
        params.localities = filtersToQueryParam(filters.localities);
      }
      if (filters.status) params.status = filters.status;
      if (filters.department) params.department = filters.department;
      if (filters.search) params.search = filters.search;
      if (filters.created_after) params.created_after = filters.created_after;
      if (filters.created_before) params.created_before = filters.created_before;

      const response = await api.exportComplaints(params);

      const url = window.URL.createObjectURL(new Blob([response.data]));
      const link = document.createElement('a');
      link.href = url;
      link.setAttribute('download', `complaints_export_${new Date().toISOString().split('T')[0]}.xlsx`);
      document.body.appendChild(link);
      link.click();
      link.parentNode.removeChild(link);
      window.URL.revokeObjectURL(url);
    } catch (error) {
      console.error('Failed to export complaints:', error);
      alert('Failed to export complaints. Please try again.');
    } finally {
      setExporting(false);
    }
  };

  const handleStatusChange = async (complaintId, newStatus, token) => {
    try {
      const response = await api.updateComplaintStatus(complaintId, newStatus, token);
      const updatedComplaint = response.data;
      setComplaints(complaints.map(c => c.id === complaintId ? { ...c, ...updatedComplaint } : c));
    } catch (error) {
      console.error('Failed to update status:', error);
      const msg = error.response?.data?.janasunani_token_number || error.response?.data?.detail || 'Failed to update status. Please try again.';
      alert(msg);
      throw error;
    }
  };

  const handleTokenChange = async (complaintId, tokenNumber) => {
    try {
      const response = await api.updateComplaintJanasunaniToken(complaintId, tokenNumber);
      const updatedComplaint = response.data;
      setComplaints(complaints.map(c => c.id === complaintId ? { ...c, ...updatedComplaint } : c));
    } catch (error) {
      console.error('Failed to update token:', error);
      const msg = error.response?.data?.janasunani_token_number || error.response?.data?.detail || 'Failed to update token. Please try again.';
      alert(msg);
      throw error;
    }
  };

  const handlePageChange = (newPage) => {
    fetchComplaints(currentFilters, newPage);
    updateUrlParams(currentFilters, newPage);
  };

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-semibold text-gray-900">Complaints</h1>
        <p className="text-sm text-gray-500">
          {pagination.count} total complaints
        </p>
      </div>

      <FilterPanel
        localityData={localityData}
        userRoles={user?.roles || []}
        onApplyFilter={handleApplyFilter}
        onExport={handleExport}
        onClearFilters={(clearedFilters) => updateUrlParams(clearedFilters, 1)}
        isAdmin={isAdmin()}
        loading={loading || exporting}
        initialFilters={currentFilters}
      />

      {loading ? (
        <div className="py-12">
          <Spinner size="lg" className="mx-auto" />
        </div>
      ) : (
          <ComplaintTable
            complaints={complaints}
            onStatusChange={handleStatusChange}
            onTokenChange={handleTokenChange}
            pagination={pagination}
            onPageChange={handlePageChange}
          />
      )}
    </div>
  );
}

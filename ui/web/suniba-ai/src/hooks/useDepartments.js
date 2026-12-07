import { useState, useEffect } from 'react';
import { api } from '../api/client';
import { cacheService } from '../services/cacheService';

export function useDepartments() {
  const [departments, setDepartments] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    const fetchDepartments = async () => {
      const cached = cacheService.getDepartments();
      if (cached) {
        setDepartments(cached);
        setLoading(false);
        return;
      }

      try {
        const response = await api.getDepartments();
        const deptList = response.data;
        setDepartments(deptList);
        cacheService.setDepartments(deptList);
      } catch (err) {
        setError('Failed to load departments');
        console.error('Error fetching departments:', err);
      } finally {
        setLoading(false);
      }
    };

    fetchDepartments();
  }, []);

  return { departments, loading, error };
}

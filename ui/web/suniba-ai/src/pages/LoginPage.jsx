import { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { ExclamationCircleIcon } from '@heroicons/react/20/solid';
import { useAuth } from '../contexts/AuthContext';
import { api } from '../api/client';
import Spinner from '../components/common/Spinner';
import Modal from '../components/common/Modal';

export default function LoginPage() {
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);
  const [showForgotPassword, setShowForgotPassword] = useState(false);
  const [forgotPasswordConfig, setForgotPasswordConfig] = useState(null);

  const { login, isAuthenticated } = useAuth();
  const navigate = useNavigate();

  useEffect(() => {
    if (isAuthenticated) {
      navigate('/complaints');
    }
  }, [isAuthenticated, navigate]);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setLoading(true);

    try {
      await login(username, password);
      setError('');
      navigate('/complaints');
    } catch (err) {
      setError(err.response?.data?.detail || 'Login failed. Please check your credentials.');
    } finally {
      setLoading(false);
    }
  };

  const handleForgotPassword = async () => {
    try {
      const response = await api.getForgotPasswordConfig();
      setForgotPasswordConfig(response.data);
      setShowForgotPassword(true);
    } catch (err) {
      setForgotPasswordConfig({
        message: 'Contact administrator to reset password.',
        email: '',
        phone: '',
      });
      setShowForgotPassword(true);
    }
  };

  return (
    <div className="min-h-screen flex items-center justify-center bg-gray-100 py-12 px-4 sm:px-6 lg:px-8">
      <div className="max-w-md w-full space-y-8">
        <div>
          <h1 className="text-center text-3xl font-bold text-gray-900">
            Aamar Sahayak
          </h1>
          <h2 className="mt-2 text-center text-xl text-gray-600">
            Complaint Management System
          </h2>
          <p className="mt-4 text-center text-sm text-gray-500">
            Sign in to manage complaints
          </p>
        </div>

        <div className="bg-white shadow rounded-lg p-8">
          <form className="space-y-6" onSubmit={handleSubmit}>
            {error && (
              <div className="rounded-md bg-red-50 border-l-4 border-red-500 p-4">
                <div className="flex items-center">
                  <ExclamationCircleIcon className="h-5 w-5 text-red-500 mr-3 flex-shrink-0" />
                  <span className="text-sm text-red-700">{error}</span>
                </div>
              </div>
            )}

            <div>
              <label htmlFor="username" className="block text-sm font-medium text-gray-700">
                Username
              </label>
              <input
                id="username"
                name="username"
                type="text"
                autoComplete="username"
                required
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                className="mt-1 input-field"
                placeholder="Enter your username"
              />
            </div>

            <div>
              <label htmlFor="password" className="block text-sm font-medium text-gray-700">
                Password
              </label>
              <input
                id="password"
                name="password"
                type="password"
                autoComplete="current-password"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="mt-1 input-field"
                placeholder="Enter your password"
              />
            </div>

            <div className="flex items-center justify-between">
              <button
                type="button"
                onClick={handleForgotPassword}
                className="text-sm text-primary-600 hover:text-primary-500"
              >
                Forgot password?
              </button>
            </div>

            <button
              type="submit"
              disabled={loading}
              className="w-full btn-primary py-2.5"
            >
              {loading ? (
                <span className="flex items-center justify-center">
                  <Spinner size="sm" className="mr-2" />
                  Signing in...
                </span>
              ) : (
                'Sign in'
              )}
            </button>
          </form>
        </div>
      </div>

      <Modal
        isOpen={showForgotPassword}
        onClose={() => setShowForgotPassword(false)}
        title="Reset Password"
      >
        <div className="space-y-4">
          <p className="text-gray-600">
            {forgotPasswordConfig?.message || 'Contact administrator to reset password.'}
          </p>
          {forgotPasswordConfig?.email && (
            <p className="text-sm">
              <span className="font-medium">Email:</span>{' '}
              <a href={`mailto:${forgotPasswordConfig.email}`} className="text-primary-600 hover:text-primary-500">
                {forgotPasswordConfig.email}
              </a>
            </p>
          )}
          {forgotPasswordConfig?.phone && (
            <p className="text-sm">
              <span className="font-medium">Phone:</span>{' '}
              <a href={`tel:${forgotPasswordConfig.phone}`} className="text-primary-600 hover:text-primary-500">
                {forgotPasswordConfig.phone}
              </a>
            </p>
          )}
          <div className="mt-4">
            <button
              type="button"
              onClick={() => setShowForgotPassword(false)}
              className="btn-secondary w-full"
            >
              Close
            </button>
          </div>
        </div>
      </Modal>
    </div>
  );
}

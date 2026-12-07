import { useState, useEffect } from 'react';
import { Navigate } from 'react-router-dom';
import { ArrowPathIcon, ArrowDownTrayIcon } from '@heroicons/react/20/solid';
import { useAuth } from '../contexts/AuthContext';
import { api } from '../api/client';
import Spinner from '../components/common/Spinner';

export default function WordCloudPage() {
  const { canViewWordCloud } = useAuth();
  const [imageUrl, setImageUrl] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  // Check permissions
  if (!canViewWordCloud()) {
    return <Navigate to="/complaints" replace />;
  }

  const fetchWordCloud = async () => {
    setLoading(true);
    setError(null);
    try {
      const response = await api.getWordCloud();
      const blob = new Blob([response.data], { type: 'image/png' });
      const url = URL.createObjectURL(blob);
      setImageUrl(url);
    } catch (err) {
      if (err.response?.status === 403) {
        setError("You don't have permission to view the word cloud.");
      } else if (err.response?.status === 404) {
        setError('No user messages found to generate word cloud.');
      } else {
        setError('Failed to load word cloud. Please try again.');
      }
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchWordCloud();

    // Cleanup URL object on unmount
    return () => {
      if (imageUrl) {
        URL.revokeObjectURL(imageUrl);
      }
    };
  }, []);

  const handleDownload = () => {
    if (!imageUrl) return;

    const link = document.createElement('a');
    link.href = imageUrl;
    link.download = `wordcloud_${new Date().toISOString().split('T')[0]}.png`;
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
  };

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-semibold text-gray-900">Word Cloud</h1>
        <div className="flex gap-3">
          <button
            onClick={fetchWordCloud}
            disabled={loading}
            className="btn-secondary flex items-center"
          >
            <ArrowPathIcon className={`h-4 w-4 mr-1 ${loading ? 'animate-spin' : ''}`} />
            Refresh
          </button>
          {imageUrl && (
            <button
              onClick={handleDownload}
              className="btn-primary flex items-center"
            >
              <ArrowDownTrayIcon className="h-4 w-4 mr-1" />
              Download
            </button>
          )}
        </div>
      </div>

      <div className="bg-white shadow rounded-lg overflow-hidden">
        <div className="p-6">
          {loading ? (
            <div className="py-24">
              <Spinner size="lg" className="mx-auto" />
              <p className="text-center text-gray-500 mt-4">Generating word cloud...</p>
            </div>
          ) : error ? (
            <div className="py-24 text-center">
              <p className="text-red-600">{error}</p>
              <button
                onClick={fetchWordCloud}
                className="mt-4 btn-secondary"
              >
                Try Again
              </button>
            </div>
          ) : imageUrl ? (
            <div className="flex justify-center">
              <img
                src={imageUrl}
                alt="Word Cloud"
                className="max-w-full h-auto rounded-lg shadow-sm"
              />
            </div>
          ) : null}
        </div>
      </div>

      <div className="bg-gray-50 rounded-lg p-4">
        <h2 className="text-sm font-medium text-gray-700 mb-2">About this Word Cloud</h2>
        <p className="text-sm text-gray-600">
          This word cloud is generated from user messages in conversations.
          Larger words indicate higher frequency of use. Common words and
          stopwords are filtered out to highlight meaningful terms.
        </p>
      </div>
    </div>
  );
}

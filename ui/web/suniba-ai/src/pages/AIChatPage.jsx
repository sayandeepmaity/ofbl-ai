import { Navigate } from 'react-router-dom';
import { ChatBubbleLeftRightIcon } from '@heroicons/react/24/outline';
import { useAuth } from '../contexts/AuthContext';

export default function AIChatPage() {
  const { canViewAIChat } = useAuth();

  // Check permissions
  if (!canViewAIChat()) {
    return <Navigate to="/complaints" replace />;
  }

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-semibold text-gray-900">AI Chat</h1>

      <div className="bg-white shadow rounded-lg overflow-hidden">
        <div className="p-12 text-center">
          <ChatBubbleLeftRightIcon className="mx-auto h-16 w-16 text-gray-400" />
          <h2 className="mt-4 text-lg font-medium text-gray-900">AI Chat Interface</h2>
          <p className="mt-2 text-sm text-gray-500 max-w-md mx-auto">
            The AI Chat feature allows you to interact with the RAG-based
            knowledge system. Ask questions about government services and
            get AI-powered responses based on indexed documents.
          </p>
          <div className="mt-6">
            <span className="inline-flex items-center rounded-full bg-yellow-100 px-3 py-1 text-sm font-medium text-yellow-800">
              Coming Soon
            </span>
          </div>
        </div>
      </div>

      <div className="bg-gray-50 rounded-lg p-4">
        <h3 className="text-sm font-medium text-gray-700 mb-2">Feature Preview</h3>
        <ul className="text-sm text-gray-600 space-y-1 list-disc list-inside">
          <li>Ask questions in English or Odia</li>
          <li>Get answers from indexed government documents</li>
          <li>View source citations for responses</li>
          <li>Conversational context maintained across messages</li>
        </ul>
      </div>
    </div>
  );
}

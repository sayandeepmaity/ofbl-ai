import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { AuthProvider } from './contexts/AuthContext';
import MainLayout from './components/layout/MainLayout';
import LoginPage from './pages/LoginPage';
import ComplaintsPage from './pages/ComplaintsPage';
import ComplaintDetailPage from './pages/ComplaintDetailPage';
import ProfilePage from './pages/ProfilePage';
import UserManagementPage from './pages/UserManagementPage';
import WordCloudPage from './pages/WordCloudPage';
import AIChatPage from './pages/AIChatPage';
import StatisticsPage from './pages/StatisticsPage';

function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <Routes>
          {/* Public routes */}
          <Route path="/login" element={<LoginPage />} />

          {/* Protected routes */}
          <Route element={<MainLayout />}>
            <Route path="/complaints" element={<ComplaintsPage />} />
            <Route path="/complaints/:id" element={<ComplaintDetailPage />} />
            <Route path="/profile" element={<ProfilePage />} />
            <Route path="/users" element={<UserManagementPage />} />
            <Route path="/wordcloud" element={<WordCloudPage />} />
            <Route path="/ai-chat" element={<AIChatPage />} />
            <Route path="/statistics" element={<StatisticsPage />} />
          </Route>

          {/* Default redirect */}
          <Route path="/" element={<Navigate to="/complaints" replace />} />
          <Route path="*" element={<Navigate to="/complaints" replace />} />
        </Routes>
      </AuthProvider>
    </BrowserRouter>
  );
}

export default App;

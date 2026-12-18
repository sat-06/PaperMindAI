import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { ProtectedRoute } from "./components/ProtectedRoute";
import { AuthProvider } from "./context/AuthContext";
import { ToastProvider } from "./context/ToastContext";
import { DashboardLayout } from "./layouts/DashboardLayout";
import { AudioPage } from "./pages/AudioPage";
import { ChatPage } from "./pages/ChatPage";
import { ComparisonPage } from "./pages/ComparisonPage";
import { DashboardOverview } from "./pages/DashboardOverview";
import { LandingPage } from "./pages/LandingPage";
import { LibraryPage } from "./pages/LibraryPage";
import { LoginPage } from "./pages/LoginPage";
import { RegisterPage } from "./pages/RegisterPage";
import { ReportsPage } from "./pages/ReportsPage";
import { ResearchGapsPage } from "./pages/ResearchGapsPage";
import { SearchPage } from "./pages/SearchPage";
import { SettingsPage } from "./pages/SettingsPage";
import { SummarizationPage } from "./pages/SummarizationPage";
import { TranslationPage } from "./pages/TranslationPage";

export function App() {
  return (
    <ToastProvider>
      <AuthProvider>
        <BrowserRouter>
          <Routes>
            <Route path="/" element={<LandingPage />} />
            <Route path="/login" element={<LoginPage />} />
            <Route path="/register" element={<RegisterPage />} />

            <Route
              path="/dashboard"
              element={
                <ProtectedRoute>
                  <DashboardLayout />
                </ProtectedRoute>
              }
            >
              <Route index element={<DashboardOverview />} />
              <Route path="library" element={<LibraryPage />} />
              <Route path="assistant" element={<ChatPage />} />
              <Route path="summaries" element={<SummarizationPage />} />
              <Route path="comparison" element={<ComparisonPage />} />
              <Route path="research-gaps" element={<ResearchGapsPage />} />
              <Route path="search" element={<SearchPage />} />
              <Route path="translation" element={<TranslationPage />} />
              <Route path="audio" element={<AudioPage />} />
              <Route path="reports" element={<ReportsPage />} />
              <Route path="settings" element={<SettingsPage />} />
            </Route>

            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </BrowserRouter>
      </AuthProvider>
    </ToastProvider>
  );
}

export default App;


import { Component, type ReactNode } from "react"
import {
  BrowserRouter,
  Route,
  Routes,
} from "react-router-dom"

import { TenantProvider } from "@/contexts/TenantContext"
import { AuthProvider } from "@/contexts/AuthContext"
import { ProtectedRoute } from "@/components/auth/ProtectedRoute"
import { AppShell } from "@/components/layout/AppShell"
import { NotFoundPage } from "@/pages/errors/NotFoundPage"
import { ServerErrorPage } from "@/pages/errors/ServerErrorPage"
import DesignSystemPage from "@/pages/DesignSystemPage"
import HomePage from "@/pages/HomePage"
import LoginPage from "@/pages/LoginPage"
import RegisterPage from "@/pages/RegisterPage"
import TenantManagementPage from "@/pages/TenantManagementPage"
import TeamManagementPage from "@/pages/TeamManagementPage"
import LeadManagementPage from "@/pages/LeadManagementPage"
import CustomerManagementPage from "@/pages/CustomerManagementPage"
import TenantSettingsPage from "@/pages/TenantSettingsPage"
import ProposalManagementPage from "@/pages/ProposalManagementPage"
import SurveyManagementPage from "@/pages/SurveyManagementPage"
import SurveyDetailPage from "@/pages/SurveyDetailPage"
import InventoryManagementPage from "@/pages/InventoryManagementPage"
import ProjectManagementPage from "@/pages/ProjectManagementPage"
import DesignManagementPage from "@/pages/DesignManagementPage"
import DashboardPage from "@/pages/DashboardPage"

interface ErrorBoundaryProps {
  children: ReactNode
}

interface ErrorBoundaryState {
  hasError: boolean
  error?: Error
}

class AppErrorBoundary extends Component<
  ErrorBoundaryProps,
  ErrorBoundaryState
> {
  state: ErrorBoundaryState = {
    hasError: false,
  }

  static getDerivedStateFromError(error: Error): ErrorBoundaryState {
    return { hasError: true, error }
  }

  render() {
    if (this.state.hasError) {
      return <ServerErrorPage error={this.state.error} />
    }

    return this.props.children
  }
}

export default function App() {
  return (
    <TenantProvider>
      <AuthProvider>
        <BrowserRouter>
          <AppErrorBoundary>
            <Routes>
              <Route path="/" element={<HomePage />} />
              <Route path="/login" element={<LoginPage />} />
              <Route path="/register" element={<RegisterPage />} />

              <Route element={<ProtectedRoute />}>
                <Route path="/app" element={<AppShell />}>
                  <Route index element={<DashboardPage />} />

                  <Route element={<ProtectedRoute roles={["platform_admin"]} />}>
                    <Route
                      path="admin/tenants"
                      element={<TenantManagementPage />}
                    />
                  </Route>

                  <Route
                    element={
                      <ProtectedRoute
                        roles={["tenant_admin", "sales", "read_only"]}
                      />
                    }
                  >
                    <Route path="leads" element={<LeadManagementPage />} />
                    <Route path="customers" element={<CustomerManagementPage />} />
                    <Route path="proposals" element={<ProposalManagementPage />} />
                    <Route path="proposals/new" element={<ProposalManagementPage />} />
                    <Route path="proposals/:proposalId" element={<ProposalManagementPage />} />
                  </Route>

                  <Route
                    element={
                      <ProtectedRoute
                        roles={["tenant_admin", "project_manager", "read_only"]}
                      />
                    }
                  >
                    <Route path="projects" element={<ProjectManagementPage />} />
                    <Route path="projects/:projectId" element={<ProjectManagementPage />} />
                  </Route>

                  <Route
                    element={
                      <ProtectedRoute
                        roles={["tenant_admin", "design_engineer", "project_manager", "read_only"]}
                      />
                    }
                  >
                    <Route path="designs" element={<DesignManagementPage />} />
                  </Route>

                  <Route
                    element={
                      <ProtectedRoute
                        roles={["tenant_admin", "project_manager", "read_only", "sales"]}
                      />
                    }
                  >
                    <Route path="inventory" element={<InventoryManagementPage />} />
                  </Route>

                  <Route
                    element={
                      <ProtectedRoute
                        roles={["tenant_admin", "project_manager", "survey_engineer"]}
                      />
                    }
                  >
                    <Route path="surveys" element={<SurveyManagementPage />} />
                    <Route path="surveys/:surveyId" element={<SurveyDetailPage />} />
                  </Route>

                  <Route element={<ProtectedRoute roles={["tenant_admin"]} />}>
                    <Route
                      path="admin/team"
                      element={<TeamManagementPage />}
                    />
                    <Route
                      path="settings"
                      element={<TenantSettingsPage />}
                    />
                  </Route>
                </Route>
              </Route>

              <Route
                path="/design-system"
                element={<DesignSystemPage />}
              />

              <Route path="*" element={<NotFoundPage />} />
            </Routes>
          </AppErrorBoundary>
        </BrowserRouter>
      </AuthProvider>
    </TenantProvider>
  )
}






const adminHost = import.meta.env?.VITE_ADMIN_HOST || 'admin.enshora.kro.kr'

export const isAdminSite = window.location.hostname === adminHost

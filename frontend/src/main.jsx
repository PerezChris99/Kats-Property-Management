import React, { useLayoutEffect } from 'react';
import { createRoot } from 'react-dom/client';
import { createBrowserRouter, RouterProvider } from 'react-router-dom';
import { RouteFailure } from './RouteFailure';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import App from './App';
import './styles.css';
import './worldclass.css';
import './site/redesign.css';
import './workspace.css';
import './dashboard-polish.css';
import './site/public-elevated.css';
import './update-notice.css';

function BootProgressDismissal() {
  useLayoutEffect(() => {
    document.getElementById('kats-boot-progress')?.remove();
  }, []);
  return null;
}

const element = document.getElementById('root');
if (!element)
    throw new Error('Missing root');
const router = createBrowserRouter([{
  path: '/*', element: <App />, errorElement: <RouteFailure />
}]);
createRoot(element).render(<React.StrictMode>
    <QueryClientProvider client={new QueryClient()}>
      <BootProgressDismissal />
      <RouterProvider router={router} />
    </QueryClientProvider>
  </React.StrictMode>);
if ('serviceWorker' in navigator && import.meta.env.PROD) {
    const register = () => navigator.serviceWorker.register('/sw.js', {updateViaCache: 'none'})
        .catch(() => console.warn('Offline support could not be registered.'));
    if (document.readyState === 'complete') void register();
    else window.addEventListener('load', register, {once: true});
}

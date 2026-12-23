/** Address of the FastAPI server. Override with VITE_BACKEND_URL when building. */
export const BACKEND_URL: string = import.meta.env.VITE_BACKEND_URL ?? 'http://127.0.0.1:8000';

import { httpClient } from './client';
import { staticClient } from './static';
import type { EvacApiClient } from './types';

export const isStaticMode = import.meta.env.VITE_MODE === 'static';
export const api: EvacApiClient = isStaticMode ? staticClient : httpClient;
export * from './types';
export { ApiClientError } from './client';

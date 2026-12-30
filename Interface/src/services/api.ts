import { example } from '../mocks/business'
import type { Dashboard } from '../types/business'

// Point de substitution pour le futur client FastAPI.
export const api = { dashboard: (): Dashboard => example }

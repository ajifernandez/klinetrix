export interface ClinicFiscalDraft {
  legal_name: string
  tax_id: string
  address: string
  phone: string
  email: string
  invoice_prefix: string
}

export interface ClinicAddonDraft {
  code: string
  name: string
  description: string | null
  monthly_price: number
  pricing_model: string
  is_active: boolean
  released: boolean
  included_units: number
  unit_price: number
  unit_label: string | null
  enabled: boolean
  custom_price: string
  quantity: string
  expires_at: string | null
  notes: string | null
}

export interface ClinicOverrideDraft {
  monthly_price: string
  included_workstations: string
  doctors_limit: string
  included_users: string
  excess_workstation_price: string
  excess_doctor_price: string
  excess_user_price: string
  notes: string
}

export interface ClinicDiscountDraft {
  id: number
  line_type: 'discount' | 'charge'
  kind: 'percent' | 'fixed'
  value: number
  applies_to: 'all' | 'plan' | 'addons'
  reason: string
  remaining_uses: number | null
  valid_from: string | null
  valid_to: string | null
  is_active: boolean
  by: string | null
  created_at: string
}

export interface PendingDiscountDraft {
  line_type: 'discount' | 'charge'
  kind: 'percent' | 'fixed'
  value: string
  applies_to: 'all' | 'plan' | 'addons'
  reason: string
  invoices: string
  unlimited: boolean
}

export interface ClinicConfigurationDraft {
  planId: string
  billableWorkstations: string
  fiscalData: ClinicFiscalDraft
  addons: ClinicAddonDraft[]
  override: ClinicOverrideDraft
  discounts: ClinicDiscountDraft[]
  discountsToAdd: PendingDiscountDraft[]
  removeDiscountIds: number[]
  discountForm: PendingDiscountDraft
}

export const EMPTY_PENDING_DISCOUNT: PendingDiscountDraft = {
  line_type: 'discount',
  kind: 'percent',
  value: '',
  applies_to: 'all',
  reason: '',
  invoices: '1',
  unlimited: false,
}
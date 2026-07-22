/* Companies view model. The wire shape (CompanyRead) has more fields than the
   list needs; we type and map ONLY what is displayed — extra JSON fields are
   ignored. This is the module's wire→view boundary (same pattern as AdminUser).
   Widen it when a surface actually renders more. */

/** Subset of the backend CompanyRead we actually consume. */
export interface CompanyRaw {
  id: string;
  name: string;
  industry: string | null;
  created_at: string;
}

export interface Company {
  id: string;
  name: string;
  industry: string | null;
  createdAt: string;
}

export function toCompany(raw: CompanyRaw): Company {
  return {
    id: raw.id,
    name: raw.name,
    industry: raw.industry,
    createdAt: raw.created_at,
  };
}

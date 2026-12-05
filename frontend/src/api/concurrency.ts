// Optimistic lock helper (API spec 0.5.3): PATCH/PUT bodies carry the updated_at read earlier;
// a mismatch returns 409 CONCURRENT_UPDATE.

export function withUpdatedAt<T extends Record<string, unknown>>(body: T, updatedAt: string): T & { updated_at: string } {
  if (!updatedAt) throw new Error('updated_at is required for PATCH/PUT on optimistic-lock resources')
  return { ...body, updated_at: updatedAt }
}

const MUTATE = new Set(["administrator", "ml_engineer"]);

export function canExport(role: string): boolean {
  return role !== "viewer";
}

export function canQueueForecast(role: string): boolean {
  return role !== "viewer";
}

export function canMutateOperations(role: string): boolean {
  return MUTATE.has(role);
}

export function canAdminister(role: string): boolean {
  return role === "administrator";
}

export function writesAllowed(role: string, demoMode: boolean): boolean {
  return canMutateOperations(role) && !demoMode;
}

export function administrationAllowed(role: string, demoMode: boolean): boolean {
  return canAdminister(role) && !demoMode;
}

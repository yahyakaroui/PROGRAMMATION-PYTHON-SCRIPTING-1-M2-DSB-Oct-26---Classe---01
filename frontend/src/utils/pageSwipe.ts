export function isHorizontalSwipe(dx: number, dy: number, touches = 1): boolean {
  return touches === 1 && Math.abs(dx) > 18 && Math.abs(dx) > Math.abs(dy) * 1.8;
}
export function swipeDestination(page: string, dx: number, dy: number): '/' | '/dashboard' | null {
  if (!isHorizontalSwipe(dx, dy) || Math.abs(dx) < 60) return null;
  if (page === '/' && dx < 0) return '/dashboard';
  if (page === '/dashboard' && dx > 0) return '/';
  return null;
}

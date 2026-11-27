/** Route a Jitsi room URL through /video-room so the connection states and pre-join apply. */
export function videoRoomHref(jitsiUrl: string): string {
  try {
    const u = new URL(jitsiUrl)
    return `/video-room?room=${encodeURIComponent(u.pathname.replace(/^\//, ''))}&domain=${encodeURIComponent(u.host)}`
  } catch {
    return jitsiUrl
  }
}

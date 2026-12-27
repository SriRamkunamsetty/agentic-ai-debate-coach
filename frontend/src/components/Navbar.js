"use client";

import Link from 'next/link';
import { usePathname, useRouter } from 'next/navigation';
import { useState, useEffect, useLayoutEffect, useRef, useCallback } from 'react';
import { apiFetch, clearAuth, getStoredUser, logoutSession } from '../lib/api';

const NAV_ITEMS = [
  { href: '/', label: 'Home' },
  { href: '/arena', label: 'Arena' },
  { href: '/drills', label: 'Drills' },
  { href: '/simulation', label: 'Simulate' },
  { href: '/presentation', label: 'Vocals' },
  { href: '/dashboard', label: 'Analytics' },
  { href: '/reports', label: 'Reports' },
  { href: '/about', label: 'About' },
];

function formatRelativeTime(timestamp) {
  if (!timestamp) return '';
  const parsed = new Date(timestamp);
  if (Number.isNaN(parsed.getTime())) return String(timestamp);
  const diffMin = Math.floor((Date.now() - parsed.getTime()) / 60000);
  if (diffMin < 1) return 'Just now';
  if (diffMin < 60) return `${diffMin}m ago`;
  const diffHr = Math.floor(diffMin / 60);
  if (diffHr < 24) return `${diffHr}h ago`;
  return parsed.toLocaleDateString(undefined, { month: 'short', day: 'numeric' });
}

export default function Navbar() {
  const pathname = usePathname();
  const router = useRouter();

  const [user, setUser] = useState(null);
  const [notifications, setNotifications] = useState([]);
  const [showNotifs, setShowNotifs] = useState(false);
  const [showProfileMenu, setShowProfileMenu] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [scrolled, setScrolled] = useState(false);

  const [activeThumb, setActiveThumb] = useState({ left: 0, width: 0, visible: false });
  const [hoverLens, setHoverLens] = useState({ left: 0, width: 0, visible: false });

  const trackRef = useRef(null);
  const linkRefs = useRef({});
  const notifRef = useRef(null);
  const profileRef = useRef(null);

  const activeHref = NAV_ITEMS.find((item) =>
    item.href === '/' ? pathname === '/' : pathname?.startsWith(item.href)
  )?.href;

  const updateActiveThumb = useCallback(() => {
    const trackEl = trackRef.current;
    const activeEl = activeHref ? linkRefs.current[activeHref] : null;
    if (!trackEl || !activeEl) {
      setActiveThumb((prev) => ({ ...prev, visible: false }));
      return;
    }
    setActiveThumb({
      left: activeEl.offsetLeft,
      width: activeEl.offsetWidth,
      visible: true,
    });
  }, [activeHref]);

  useLayoutEffect(() => {
    updateActiveThumb();
  }, [updateActiveThumb, user]);

  useEffect(() => {
    if (!trackRef.current || typeof ResizeObserver === 'undefined') return undefined;
    const ro = new ResizeObserver(() => updateActiveThumb());
    ro.observe(trackRef.current);
    window.addEventListener('resize', updateActiveThumb);
    return () => {
      ro.disconnect();
      window.removeEventListener('resize', updateActiveThumb);
    };
  }, [updateActiveThumb]);

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 20);
    onScroll();
    window.addEventListener('scroll', onScroll, { passive: true });
    return () => window.removeEventListener('scroll', onScroll);
  }, []);

  const fetchNotifications = useCallback(async () => {
    try {
      const data = await apiFetch('/notifications/my-alerts?limit=20');
      setNotifications(Array.isArray(data) ? data : []);
    } catch (err) {
      if (err.status === 401) {
        clearAuth();
        setUser(null);
      }
      setNotifications([]);
    }
  }, []);

  useEffect(() => {
    const syncAuth = () => {
      const stored = getStoredUser();
      if (stored?.access_token) {
        setUser(stored);
        fetchNotifications();
      } else {
        setUser(null);
        setNotifications([]);
      }
    };

    syncAuth();
    window.addEventListener('logos-auth-change', syncAuth);
    window.addEventListener('storage', syncAuth);
    const interval = setInterval(() => {
      if (document.visibilityState === 'visible' && getStoredUser()?.access_token) {
        fetchNotifications();
      }
    }, 30000);

    return () => {
      window.removeEventListener('logos-auth-change', syncAuth);
      window.removeEventListener('storage', syncAuth);
      clearInterval(interval);
    };
  }, [fetchNotifications]);

  // Close popovers on outside click / route change / Escape
  useEffect(() => {
    setShowNotifs(false);
    setShowProfileMenu(false);
    setMobileOpen(false);
  }, [pathname]);

  useEffect(() => {
    const handleOutside = (event) => {
      if (notifRef.current && !notifRef.current.contains(event.target)) setShowNotifs(false);
      if (profileRef.current && !profileRef.current.contains(event.target)) setShowProfileMenu(false);
    };
    const handleKey = (event) => {
      if (event.key === 'Escape') {
        setShowNotifs(false);
        setShowProfileMenu(false);
        setMobileOpen(false);
      }
    };
    document.addEventListener('mousedown', handleOutside);
    document.addEventListener('keydown', handleKey);
    return () => {
      document.removeEventListener('mousedown', handleOutside);
      document.removeEventListener('keydown', handleKey);
    };
  }, []);

  const handleLinkHover = (href) => {
    const el = linkRefs.current[href];
    if (!el) return;
    setHoverLens({ left: el.offsetLeft, width: el.offsetWidth, visible: true });
  };

  const handleMarkAsRead = async (id) => {
    try {
      await apiFetch(`/notifications/read/${id}`, { method: 'POST' });
      setNotifications((prev) => prev.map((n) => (n.id === id ? { ...n, read: true } : n)));
    } catch {}
  };

  const handleMarkAllAsRead = async () => {
    try {
      await apiFetch('/notifications/read-all', { method: 'POST' });
      setNotifications((prev) => prev.map((n) => ({ ...n, read: true })));
    } catch {}
  };

  const handleLogout = async () => {
    setShowProfileMenu(false);
    setShowNotifs(false);
    setMobileOpen(false);
    await logoutSession();
    setUser(null);
    router.push('/login');
  };

  const unreadCount = notifications.filter((n) => !n.read).length;
  const firstName = (user?.full_name || 'Account').split(' ')[0];

  return (
    <header className={`liquid-nav-outer ${scrolled ? 'is-scrolled' : ''}`}>
      <nav className={`liquid-nav-pill ${scrolled ? 'is-scrolled' : ''}`} aria-label="Primary navigation">
        {/* Brand */}
        <Link href="/" className="brand-logo-container liquid-brand">
          <div className="brand-logo-icon">
            <img src="/logo.png" alt="LOGOS.AI" className="brand-logo-img" />
          </div>
          <span className="brand-logo-text liquid-brand-text">LOGOS.AI</span>
        </Link>

        {/* Center Floating Liquid Glass Track with Sliding Active Thumb */}
        <div
          ref={trackRef}
          className="liquid-nav-track"
          onMouseLeave={() => setHoverLens((prev) => ({ ...prev, visible: false }))}
        >
          <span
            aria-hidden="true"
            className={`liquid-hover-lens ${hoverLens.visible ? 'is-visible' : ''}`}
            style={{
              transform: `translate3d(${hoverLens.left}px, 0, 0)`,
              width: `${hoverLens.width}px`,
            }}
          />
          <span
            aria-hidden="true"
            className={`liquid-active-thumb ${activeThumb.visible ? 'is-visible' : ''}`}
            style={{
              transform: `translate3d(${activeThumb.left}px, 0, 0)`,
              width: `${activeThumb.width}px`,
            }}
          />
          {NAV_ITEMS.map((item) => {
            const isActive = activeHref === item.href;
            return (
              <Link
                key={item.href}
                href={item.href}
                ref={(el) => {
                  linkRefs.current[item.href] = el;
                }}
                onMouseEnter={() => handleLinkHover(item.href)}
                onFocus={() => handleLinkHover(item.href)}
                className={`liquid-nav-link ${isActive ? 'is-active' : ''}`}
              >
                {item.label}
              </Link>
            );
          })}
        </div>

        {/* Right Actions */}
        <div className="liquid-nav-actions">
          {user ? (
            <>
              {/* Glass Notification Bell */}
              <div ref={notifRef} className="liquid-popover-anchor">
                <button
                  type="button"
                  onClick={() => {
                    setShowNotifs((v) => !v);
                    setShowProfileMenu(false);
                  }}
                  aria-label={`Notifications (${unreadCount} unread)`}
                  className="liquid-icon-btn"
                >
                  <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.1" strokeLinecap="round" strokeLinejoin="round">
                    <path d="M18 8a6 6 0 0 0-12 0c0 7-3 9-3 9h18s-3-2-3-9" />
                    <path d="M13.73 21a2 2 0 0 1-3.46 0" />
                  </svg>
                  {unreadCount > 0 && (
                    <span className="liquid-badge-count">{unreadCount > 9 ? '9+' : unreadCount}</span>
                  )}
                </button>

                {showNotifs && (
                  <div className="liquid-popover liquid-notif-popover">
                    <div className="liquid-popover-header">
                      <strong>Alerts {unreadCount > 0 ? `(${unreadCount})` : ''}</strong>
                      {unreadCount > 0 && (
                        <button type="button" onClick={handleMarkAllAsRead} className="liquid-popover-action">
                          Mark all read
                        </button>
                      )}
                    </div>

                    {notifications.length === 0 ? (
                      <div className="liquid-popover-empty">All caught up. No new alerts.</div>
                    ) : (
                      <div className="liquid-notif-list">
                        {notifications.slice(0, 6).map((notif) => (
                          <button
                            type="button"
                            key={notif.id}
                            onClick={() => handleMarkAsRead(notif.id)}
                            className={`liquid-notif-item ${notif.read ? 'is-read' : ''}`}
                          >
                            <div className="liquid-notif-meta">
                              <span>{notif.category}</span>
                              <time>{formatRelativeTime(notif.timestamp)}</time>
                            </div>
                            <div className="liquid-notif-title">{notif.title}</div>
                            <div className="liquid-notif-msg">{notif.message}</div>
                          </button>
                        ))}
                      </div>
                    )}

                    <Link href="/notifications" className="liquid-popover-footer">
                      View all alerts →
                    </Link>
                  </div>
                )}
              </div>

              {/* Glass User Profile Pill */}
              <div ref={profileRef} className="liquid-popover-anchor liquid-desktop-only">
                <button
                  type="button"
                  onClick={() => {
                    setShowProfileMenu((v) => !v);
                    setShowNotifs(false);
                  }}
                  className="liquid-user-pill"
                  aria-expanded={showProfileMenu}
                >
                  {user.photo_url ? (
                    <img
                      src={user.photo_url}
                      alt={user.full_name || 'Profile'}
                      className="liquid-avatar-img"
                      referrerPolicy="no-referrer"
                    />
                  ) : (
                    <span className="liquid-avatar-fallback">
                      {(user.full_name || 'U').charAt(0).toUpperCase()}
                    </span>
                  )}
                  <span className="liquid-user-name">{firstName}</span>
                  <svg
                    width="13"
                    height="13"
                    viewBox="0 0 24 24"
                    fill="none"
                    stroke="currentColor"
                    strokeWidth="2.4"
                    strokeLinecap="round"
                    strokeLinejoin="round"
                    className={`liquid-chevron ${showProfileMenu ? 'is-open' : ''}`}
                  >
                    <polyline points="6 9 12 15 18 9" />
                  </svg>
                </button>

                {showProfileMenu && (
                  <div className="liquid-popover liquid-profile-popover">
                    <div className="liquid-profile-meta">
                      <strong>{user.full_name || 'Debater'}</strong>
                      <span>{user.email || user.role || 'Learner'}</span>
                      <span className="liquid-role-chip">{user.role || 'Learner'}</span>
                    </div>
                    <div className="liquid-menu-divider" />
                    <Link href="/dashboard" className="liquid-menu-item">Dashboard & Settings</Link>
                    <Link href="/notifications" className="liquid-menu-item">Notifications</Link>
                    <Link href="/reports" className="liquid-menu-item">Reports & Certificates</Link>
                    <div className="liquid-menu-divider" />
                    <button type="button" onClick={handleLogout} className="liquid-menu-item danger">
                      Sign Out
                    </button>
                  </div>
                )}
              </div>
            </>
          ) : (
            <div className="liquid-auth-pills liquid-desktop-only">
              <Link href="/login" className="liquid-ghost-btn">
                Sign In
              </Link>
              <Link href="/signup" className="liquid-cta-btn">
                Sign Up
              </Link>
            </div>
          )}

          {/* Mobile Menu Toggle */}
          <button
            type="button"
            className="liquid-icon-btn liquid-mobile-toggle"
            onClick={() => setMobileOpen((v) => !v)}
            aria-label="Toggle menu"
            aria-expanded={mobileOpen}
          >
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round">
              {mobileOpen ? (
                <>
                  <line x1="6" y1="6" x2="18" y2="18" />
                  <line x1="6" y1="18" x2="18" y2="6" />
                </>
              ) : (
                <>
                  <line x1="4" y1="7" x2="20" y2="7" />
                  <line x1="4" y1="12" x2="20" y2="12" />
                  <line x1="4" y1="17" x2="20" y2="17" />
                </>
              )}
            </svg>
          </button>
        </div>
      </nav>

      {/* Mobile Liquid Glass Drawer Sheet */}
      <div className={`liquid-mobile-sheet ${mobileOpen ? 'is-open' : ''}`} aria-hidden={!mobileOpen}>
        <div className="liquid-mobile-grid">
          {NAV_ITEMS.map((item) => (
            <Link
              key={item.href}
              href={item.href}
              className={`liquid-mobile-link ${activeHref === item.href ? 'is-active' : ''}`}
            >
              {item.label}
            </Link>
          ))}
          {user && (
            <Link
              href="/notifications"
              className={`liquid-mobile-link ${pathname?.startsWith('/notifications') ? 'is-active' : ''}`}
            >
              Alerts {unreadCount > 0 ? `(${unreadCount})` : ''}
            </Link>
          )}
        </div>

        <div className="liquid-mobile-footer">
          {user ? (
            <button type="button" onClick={handleLogout} className="liquid-ghost-btn" style={{ width: '100%' }}>
              Sign Out ({firstName})
            </button>
          ) : (
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.6rem', width: '100%' }}>
              <Link href="/login" className="liquid-ghost-btn" style={{ justifyContent: 'center' }}>
                Sign In
              </Link>
              <Link href="/signup" className="liquid-cta-btn" style={{ justifyContent: 'center' }}>
                Sign Up
              </Link>
            </div>
          )}
        </div>
      </div>
    </header>
  );
}

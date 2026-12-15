// Ketaby brand mark: acid-lime badge with a purple open book (and lime spine),
// matching the storefront palette (#F5C451, #1D4ED8, #0F1C2E).
export default function Logo({ className = 'w-9 h-9' }) {
  return (
    <svg
      viewBox="0 0 40 40"
      className={className}
      role="img"
      aria-label="Ketaby logo"
    >
      <rect
        x="3"
        y="3"
        width="34"
        height="34"
        rx="10"
        fill="#F5C451"
        stroke="#0F1C2E"
        strokeWidth="2"
      />
      <path
        d="M11 13.5c3-.9 6-.4 9 1.4 3-1.8 6-2.3 9-1.4v12.8c-3-.9-6-.4-9 1.4-3-1.8-6-2.3-9-1.4V13.5Z"
        fill="#1D4ED8"
        stroke="#0F1C2E"
        strokeWidth="1.8"
        strokeLinejoin="round"
      />
      <path
        d="M20 15v12.2"
        stroke="#F5C451"
        strokeWidth="1.6"
        strokeLinecap="round"
      />
      <circle cx="30.5" cy="9.5" r="2" fill="#D97706" stroke="#0F1C2E" strokeWidth="1.2" />
    </svg>
  );
}

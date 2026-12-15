// Ketaby brand mark: a deep-forest bookplate with an open book in paper white
// and a brass detail, matching the storefront palette (#2F4A3C, #F5F0E6, #D8BD8A).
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
        rx="5"
        fill="#2F4A3C"
        stroke="#26231D"
        strokeWidth="1.5"
      />
      <path
        d="M11 13.5c3-.9 6-.4 9 1.4 3-1.8 6-2.3 9-1.4v12.8c-3-.9-6-.4-9 1.4-3-1.8-6-2.3-9-1.4V13.5Z"
        fill="#F5F0E6"
        stroke="#26231D"
        strokeWidth="1.4"
        strokeLinejoin="round"
      />
      <path
        d="M20 15v12.2"
        stroke="#2F4A3C"
        strokeWidth="1.4"
        strokeLinecap="round"
      />
      <circle cx="30.5" cy="9.5" r="1.8" fill="#D8BD8A" stroke="#26231D" strokeWidth="1" />
    </svg>
  );
}

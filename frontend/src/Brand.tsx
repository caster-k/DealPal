/** Shared DealPal identity for navigation and footer. */
export function Brand() {
  return (
    <>
      <img className="brand-mark" src="/dealpal-mark.svg" width="44" height="44" alt="" aria-hidden="true" />
      <span className="brand-name">Deal<span className="brand-accent">Pal</span></span>
    </>
  );
}

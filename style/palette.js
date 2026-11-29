// 3D material palette, read from the design tokens (style/tokens.css is the only place colours are defined).
// Overlay colours that carry meaning (lift & coast, braking, ghost) are tokens too and are used by view3d.js.
import { token, tokenList } from './tokens.js';

export const PAL = {
  get sun() { return token('sun'); }, get hemiSky() { return token('hemi-sky'); }, get hemiGround() { return token('hemi-ground'); }, get fog() { return token('fog'); },
  get paddockTint() { return token('m-paddock'); }, get grass() { return token('m-grass'); }, get grassDry() { return token('m-grass-dry'); },
  get grassTip() { return token('m-grass-tip'); }, get grassBase() { return token('m-grass-root'); },
  get line() { return token('m-line'); }, get kerbRed() { return token('m-kerb-a'); }, get kerbWhite() { return token('m-kerb-b'); }, get rubber() { return token('m-rubber'); },
  get coneBlue() { return token('m-cone-left'); }, get coneYellow() { return token('m-cone-right'); }, get coneOrange() { return token('m-cone-start'); },
  get coneBand() { return token('m-cone-band'); }, get coneFoot() { return token('m-cone-foot'); },
  get steel() { return token('m-steel'); }, get concrete() { return token('m-concrete'); }, get stand() { return token('m-stand'); },
  get asphaltDark() { return token('m-asphalt-dark'); }, get glass() { return token('m-glass'); }, get pylon() { return token('m-pylon'); },
  get tentWhite() { return token('m-tent'); }, get fence() { return token('m-fence'); }, get towerBody() { return token('m-tower'); }, get gantry() { return token('m-gantry'); },
  get teams() { return tokenList('m-teams'); }, get trunk() { return token('m-trunk'); }, get leaf() { return tokenList('m-leaf'); },
  get neutral() { return token('neutral'); }, get ink() { return token('ink'); }, get ink2() { return token('ink-2'); }, get bg() { return token('bg'); },
  get mut() { return token('mut'); }, get hairline() { return token('hairline'); }, get fontDisplay() { return token('font-display'); },
  shadowInk: a => `rgba(${token('shadow-ink')}, ${a})`,
};

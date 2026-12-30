# Design system

## Sources

| Source | Kind | How it was read | Limits |
|---|---|---|---|
| `reference.png` | 2x screenshot, 2000 × 1120, lossless | Colours, boxes and text measured by script, then rebuilt in HTML from the tokens and compared | One screen, one width, still image. It calls itself a "Design fixture", so it is a sample sheet, not a product screen |

## Design language

White surfaces on a pale violet page, near-black violet text, and one strong violet that is kept for actions. Shapes are softly rounded, type is plain Arial with bold doing the work of hierarchy, and spacing is regular and comfortable.

- **Tinted neutrals**: page, text, muted text, both borders and the shadow all lean violet. The only pure grey is the placeholder.
- **One action colour**: as a flat colour, `--color-brand` appears only on buttons, about 1% of the image.
- **Two ways to lift a surface**: a 1px outline or one soft shadow, never both on the same card.
- **Consistent controls**: all four are 44px high with an 8px radius.
- **A 4px grid**: every spacing value fits it except the input's 14px side padding.
- **Two weights, four sizes**: the title is more than twice the size of any other text.

## Principles

| Do | Don't |
|---|---|
| Use `--color-brand` for actions | Use it for decoration or body text |
| Pick an outline or a shadow for a card | Combine them |
| Keep buttons and inputs at `--size-control` | Mix control heights in a row |
| Take spacing from the scale | Add in-between values |
| Tint new neutrals towards violet | Add pure greys |

## Files

- [tokens.md](tokens.md): every value, with its source, and a CSS block to copy
- [colors.md](colors.md): roles and contrast
- [typography.md](typography.md): family and text styles
- [layout.md](layout.md): spacing and page structure
- [surfaces.md](surfaces.md): radius, borders, shadow, gradient
- [components.md](components.md): button, input, card, gradient panel, badge

Copy the CSS block into the project's global stylesheet and refer to tokens by name. Change a value in `tokens.md` first.

## Confidence

45 tokens: 7 exact, 32 measured, 6 estimated, 0 proposed.

Estimated:

- `--font-sans`: Arial is what was drawn; the declared font stack is unknown
- `--weight-regular`, `--weight-bold`: Arial can't show 400 apart from 500, or 600 from 700
- `--leading-badge`, `--space-1`: only their sum, the 24px badge height, is certain
- `--radius-full`: the ends are fully round; the number is a convention

An HTML rebuild using these tokens matched the reference with no differing pixels. That confirms how the values look, not how the original code is written.

## Conflicts

There is one source, so nothing disagrees. Two oddities inside it:

- Three cards of the same size have radii of 12, 16 and 20. They are kept as three tokens; a real product may want fewer.
- `--color-text-placeholder` equals the browser default, so it may not be a design decision.

## Gaps

Not shown in the reference, and not invented here:

- Hover, focus and active states. A focus style is needed for accessibility
- Error, warning and info colours, and input errors
- Dark mode
- Breakpoints and phone layout
- Headings between 18 and 40, links, small text
- Icons, images and motion
- Navigation, tables, menus, dialogs, checkboxes, selects

Accessibility problems in the reference itself: badge text at 3.80 contrast fails AA, and the input outline is about 2.0 against white. See [colors.md](colors.md).

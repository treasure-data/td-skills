---
name: image-gen
description: Generate Instagram ad images as PNGs with composited headlines and optional logos. Use when the user asks for a finished ad visual, a static image with text, or a shareable PNG for an approved Instagram concept.
---

# Instagram Image Ad Generation

Generate **real Instagram image ads** with AI-generated visuals and composited headline text. Unlike the standard instagram-ad-ideation skill which produces HTML mockups with placeholder visuals, this skill produces **actual PNG images** ready for use.

## How It Works

This skill chains three systems together:

```
Creative Ideation (concept + copy)
    ↓
Treasure AI Studio (tas-imggen) or Treasure Work (generate_image)
    ↓
Pillow Text Compositor (headline overlay on generated image)
    ↓
open_file (display final PNG in artifact panel)
```

**Key difference from standard Instagram skill**: The `Image Concept` description and `Primary Text` become the **image generation prompt**. The `Headline` becomes the **text overlay** composited onto the final image.

---

## Output Format

### Phase 1: Text Concept Format (Initial Generation)

Generate **3-5 Instagram image ad concepts** in this text-only format:

```markdown
### Concept: [Concept Name]
**Creative Direction**: Following the "[Selected Direction Name]" approach

#### Ad Copy
- **Primary Text**: [44 chars max for Reels, otherwise 125] ([X] chars)
- **Image overlay**: [approved headline, up to 40 chars] ([X] chars)
- **Description**: [30 chars max] ([X] chars)
- **CTA Button**: [Instagram CTA option]

#### Image Generation Prompt
[Combine the visual concept description with the primary text theme into a rich,
detailed prompt for AI image generation. **If Description text is provided, incorporate
it into the prompt context.** Include composition, lighting, color palette, mood, style,
and any specific visual elements. Send this prompt to the host’s image generator.]

- **Placement and final dimensions**: [Use the placement table below]
- **Style**: [Photorealistic, illustration, flat design, etc.]
- **Mood/Tone**: [Energetic, calm, luxurious, urgent, etc.]
- **Key Visual Elements**: [Specific objects, scenes, or compositions to include]
- **Negative Prompt**: [Elements to exclude from generation]

#### Headline Overlay Style
- **Font**: [Serif/Sans-serif — maps to system font]
- **Size**: [48-96px based on text length]
- **Color**: [Hex code for text color]
- **Position**: [Bottom (default), Center, Top]
- **Text Padding**: [Pixels from edge — 60px (bottom/center), 200px (top to avoid logo)]
- **Gradient**: [Subtle/Medium/Heavy — backdrop gradient for readability]

#### Logo Overlay (if provided)
- **Logo File**: [Path to logo PNG, if brand guidelines include logo]
- **Position**: [top-right/top-left/bottom-right/bottom-left/center]
- **Size**: [80-120px width, maintains aspect ratio]
- **Padding**: [Pixels from edge, typically 40px]
- **Note**: Logo will be composited onto the AI-generated image before headline text overlay

*Image will be generated and composited after you confirm this concept.*
```

### Phase 2: Image Generation + Compositing (After Confirmation)

**ONLY generate images AFTER user confirms text concepts.** Trigger phrases:
- "Generate that image"
- "Let's see concept [X]"
- "Create the image for concept [X]"
- "Show me what that looks like"
- "Generate all of them"

When triggered, execute the full pipeline for each confirmed concept.

---

## Execution Pipeline

### Step 1: Generate the Base Image

Keep overlay text distinct from platform copy fields. Omit unsupported fields per placement. Use the confirmed placement from [Instagram](../instagram/SKILL.md). For a standalone request, propose a placement during concept selection and get confirmation before generation. Use these sizes for single images. Generate at dimensions divisible by 16, then resize to the final resolution before compositing.

| Placement | Filename key | Generate | Final PNG |
|---|---|---|---|
| Profile Feed | profile-feed | 1152x1152 | 1080x1080 |
| Explore | explore | 1152x1152 | 1080x1080 |
| Feed | feed | 1472x1840 | 1440x1800 |
| Explore Home | explore-home | 1472x1840 | 1440x1800 |
| Stories | stories | 1440x2560 | 1440x2560 |
| Reels | reels | 1440x2560 | 1440x2560 |

Use the host’s image generator once per confirmed concept. Prepare a separate working directory for each concept. These examples use the Profile Feed size.

**Treasure AI Studio** — Run `tas-imggen --help` in the sandbox to check availability and options. Pass the confirmed prompt as one quoted argument. For example, with `prompt` set to the approved text:

```bash
tas-imggen generate --prompt "$prompt" --size 1152x1152 --output source.png
```

On success, use the returned `output_path` as `source_path`. Image generation requires a [supported Studio plan](https://docs.treasure.ai/products/ai-studio/files/image-generation).

**Treasure Work** — Call the image tool and use the returned `path` as `source_path`.

```
mcp__work__generate_image(prompt="<confirmed prompt>", size="1152x1152", output_format="png")
```

If the host’s generator is unavailable, fails or returns no readable file, explain what happened. Ask for a source image or offer an HTML mockup with a placeholder. Never substitute a different concept’s image.

Check for Pillow 10.1+ and NumPy before compositing. If needed in Studio, run the combined Python snippets with `uv run --with "Pillow>=10.1" --with numpy python compositor.py` in the sandbox. Follow [compositor.md](../../references/compositor.md) Steps 1–3 in order. Keep the base path for edits and the final path for previews.

### Step 2: Prepare the Overlay Layer

Run Step 2 even without a logo to prepare the input for Step 3. Apply a logo only when supplied.

**Logo overlay workflow**:
1. User provides logo path: "Generate Instagram ad with logo at /path/to/logo.png"
2. Load and resize logo maintaining aspect ratio
3. Calculate position based on brand guidelines (default: top-right)
4. Composite logo onto base image with transparency support

For the complete logo compositing script (PIL + numpy, brightness-based auto-selection, position calculation, transparency compositing), see [`../../references/compositor.md`](../../references/compositor.md) Step 2.

**Configuration fields**:
- `LOGO_DARK_PATH` / `LOGO_LIGHT_PATH` — paths to dark and light logo variants
- `LOGO_POSITION` — `top-right` (default), `top-left`, `bottom-left`, `bottom-right`, `center`
- `LOGO_MAX_WIDTH` — pixel width (80-120px), maintains aspect ratio
- `LOGO_PADDING` — pixels from edge (default 40px)

**Behavior**: Auto-selects light/dark logo variant based on brightness sampling of the logo placement region.

---

### Step 3: Composite Headline Text

Use Python Pillow to overlay the **Headline** text onto the generated image (with logo if provided), using the styling defined in `Headline Overlay Style`.

Supports single-line or two-line treatment (headline at top + subtitle/brand at bottom).

For the complete headline compositing script (PIL ImageDraw/ImageFont, gradient overlay, font loading, text positioning, shadow effects, subtitle support), see [`../../references/compositor.md`](../../references/compositor.md) Step 3.

**Configuration fields**:
- `HEADLINE_TEXT` — the headline from the confirmed concept
- `FONT_STYLE` — `serif` (Georgia Bold), `sans` (Arial Bold), or `helvetica`
- `FONT_SIZE` — 48-96px based on text length
- `TEXT_COLOR` — RGBA tuple
- `TEXT_POSITION` — `bottom` (default), `center`, `top`
- `TEXT_PADDING` — pixels from edge (60px for bottom/center, 200px for top)
- `GRADIENT_STYLE` — `subtle`, `medium`, `heavy`
- `SUBTITLE_TEXT` / `SUBTITLE_FONT_STYLE` / `SUBTITLE_FONT_SIZE` / `SUBTITLE_COLOR` — optional two-line treatment

### Step 4: Display the Final Image

Save the PNG in the working directory as `instagram-<placement-key>-ad-<concept-slug>-<YYYYMMDD-HHMMSS>.png`. If the name is taken, Step 3 appends `-v2`, `-v3`, etc. before `.png` to preserve earlier variants. Use the table above and a unique lowercase, hyphenated concept slug, e.g. `instagram-feed-ad-summer-sale-20260708-143022.png`. Pass the absolute `final_path` from Step 3 to `mcp__tas__open_file` in Treasure AI Studio or `mcp__work__open_file` in Treasure Work. If the viewer is unavailable, give the user the saved file path. If a preview is requested, pass this same path to the [Instagram preview workflow](../instagram/SKILL.md) and embed the PNG inline.

### Step 5: Iteration Support

After displaying, offer the user iteration options:
- **Font**: Serif, Sans, Helvetica
- **Color**: White, Warm Cream, Golden Amber, Ember Orange, or custom hex
- **Size**: 48-96px
- **Position**: Bottom, Center, Top
- **Gradient**: Subtle, Medium, Heavy
- **Two-line treatment**: Add subtitle/brand name at opposite position

Use `AskUserQuestion` with options for each parameter. Generate the variant from the same base image (no need to re-generate the AI image).

For side-by-side comparisons, stitch versions horizontally with Pillow and add labeled headers.

---

## Copy Constraints

**Image-Only Constraint**: Generate concepts for **single static images only**. No carousel, video, collection, or motion formats.

### Primary Text (44 characters for Reels, otherwise 125)
Caption text below the image. Also informs the image generation prompt.

**Formula**: [Hook] + [Benefit/Value] + [CTA hint]

### Headline (40 characters max)
**This is the text overlaid on the generated image.** Keep it short, punchy, and readable at mobile scale. Max 5-7 words.

### Description (30 characters max)
Optional additional context, often hidden in feed.

---

## CTA Button Options

**E-Commerce**: Shop Now, Buy Now, Order Now
**Lead Gen**: Sign Up, Subscribe, Download
**Engagement**: Learn More, Get Quote, Contact Us
**App**: Install Now, Use App, Play Game
**Events**: Book Now, Get Tickets

---

## Headline Overlay Style Reference

### Font Selection
| Style | Best For | System Font |
|-------|----------|-------------|
| Serif (Georgia Bold) | Luxury, editorial, classic | `/System/Library/Fonts/Supplemental/Georgia Bold.ttf` |
| Sans (Arial Bold) | Modern, tech, clean | `/System/Library/Fonts/Supplemental/Arial Bold.ttf` |
| Helvetica | Minimal, universal | `/System/Library/Fonts/Helvetica.ttc` |

### Font Size by Text Length
| Headline Length | Recommended Size |
|-----------------|------------------|
| 1-3 words | 84-96px |
| 4-5 words | 64-72px |
| 6-7 words | 48-60px |

### Text Color by Mood
| Mood | RGBA | Hex |
|------|------|-----|
| Clean/Classic | `(255, 255, 255, 255)` | #FFFFFF |
| Warm/Organic | `(255, 245, 225, 255)` | #FFF5E1 |
| Urgency/Sale | `(255, 214, 10, 255)` | #FFD60A |
| Campfire/Amber | `(255, 191, 71, 255)` | #FFBF47 |
| Luxury/Premium | `(255, 215, 0, 255)` | #FFD700 |
| Playful/Fun | `(236, 72, 153, 255)` | #EC4899 |
| Trust/Corporate | `(96, 165, 250, 255)` | #60A5FA |

### Gradient Backdrop
| Style | Alpha | Height | Best For |
|-------|-------|--------|----------|
| Subtle | 0→120 | 25% | Light/bright images |
| Medium | 0→180 | 30% | Most images (default) |
| Heavy | 0→220 | 40% | Busy/detailed images |

### Position
| Position | Best For | Padding |
|----------|----------|---------|
| Bottom (default) | Hero images, landscapes, product shots | 60px (200px if logo at bottom) |
| Center | Bold statements, announcements | Ignored (centered mathematically) |
| Top | When bottom has important visual detail | 200px (avoids logo overlap) |

---

## Image Generation Prompt Tips

Compose for the confirmed placement and reserve space for overlays. Keep important content clear of the safe zones in the Instagram placement table.

- **Do**: Be descriptive (composition, lighting, colors, mood, textures), specify style explicitly ("photorealistic", "digital illustration"), include negative prompts, leave visual breathing room where headline will go
- **Don't**: Request copyrighted characters/brand logos, use vague descriptions, forget to leave clean space in the text position area

---

## Quick Reference: Field Mapping

| Concept Field | Used For |
|---------------|----------|
| Primary Text | Instagram caption + informs image generation theme |
| Headline | Text composited onto the generated image |
| Description | Instagram ad description field + enriches image generation prompt when available |
| Image Generation Prompt | Sent to the host’s image generator |
| Headline Overlay Style | Controls Pillow text compositing parameters |

---

**Tip**: Instagram ads work best when they don't look like ads. Aim for AI-generated visuals that feel natural in users' feeds while the headline reinforces the offer clearly.

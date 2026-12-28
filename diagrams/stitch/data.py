# Stitch map — Official Stitch Design plugin (9 skills) + google-labs-code/stitch-skills (16 skills)
VERSION = "1.0.0"

# group: (id, region label, archify node type, legend label)
GROUPS = [
    ("found", "Foundation",              "cloud",      "foundation / tokens"),
    ("imp",   "Import · from code",      "messagebus", "import from code"),
    ("des",   "Explore & generate",      "frontend",   "explore & generate"),
    ("ref",   "Critique & edit",         "security",   "critique & edit"),
    ("bld",   "Build · to code",         "backend",    "build to code"),
    ("util",  "Present & share · use any time, in any order", "database", "present & share"),
]

# id, label, group, trigger, pack
C = [
    ("router",               "stitch-plugin",            "found", "opens, previews & routes",  "official"),
    # Stage 1: Foundation
    ("enhance-prompt",       "enhance-prompt",           "found", "polish rough UI prompt",    "bundle"),
    ("design-md",            "design-md",                "found", "create & apply DESIGN.md",  "official"),
    ("site-md",              "site-md",                  "found", "write SITE.md site spec",   "bundle"),
    ("taste-design",         "taste-design",             "found", "anti-generic UI tokens",    "bundle"),
    ("manage-design-system", "manage-design-system",     "found", "upload & apply themes",     "bundle"),
    # Stage 2: Import
    ("code-to-design",       "code-to-design",           "imp",   "capture app to Stitch",     "official"),
    ("stitch-code-to-design","stitch::code-to-design",   "imp",   "HTML + tokens + upload",    "bundle"),
    ("extract-static-html",  "extract-static-html",      "imp",   "inline CSS/img snapshot",   "bundle"),
    ("extract-design-md",    "extract-design-md",        "imp",   "scan repo for tokens",      "bundle"),
    ("upload-to-stitch",     "upload-to-stitch",         "imp",   "upload HTML & mockups",     "bundle"),
    # Stage 3: Explore & generate
    ("explore-designs",      "explore-designs",          "des",   "new screens & variants",    "official"),
    ("generate-design",      "stitch::generate-design",  "des",   "text/image to Stitch UI",   "bundle"),
    ("stitch-loop",          "stitch-loop",              "des",   "multi-page site builder",   "bundle"),
    # Stage 4: Critique & edit
    ("design-critique",      "design-critique",          "ref",   "UX, visual & a11y audit",   "official"),
    ("edit-design",          "edit-design",              "ref",   "targeted screen tweaks",    "official"),
    # Stage 5: Build
    ("design-to-code",       "design-to-code",           "bld",   "ship screen to repo",       "official"),
    ("react-components",     "stitch::react-components", "bld",   "validated React system",    "bundle"),
    ("react-native",         "stitch::react-native",     "bld",   "React Native + styles",     "bundle"),
    ("react-vite-dashboard", "react-vite-dashboard",     "bld",   "Vite + TanStack UI",        "bundle"),
    ("shadcn-ui",            "shadcn-ui",                "bld",   "build with shadcn/ui",      "bundle"),
    # Utilities / Present & Share
    ("visual-boards",        "visual-boards",            "util",  "boards, maps & uploads",    "official"),
    ("slide-decks",          "slide-decks",              "util",  "16:9 visual pitch decks",   "official"),
    ("remotion",             "remotion",                 "util",  "walkthrough videos",        "bundle"),
    ("design-md-util",       "design-md (util)",         "util",  "Stitch → DESIGN.md",        "bundle"),
]

STAGES = [
    ("found", "Foundation", "prompts & tokens",     ["enhance-prompt", "design-md", "site-md", "taste-design", "manage-design-system"]),
    ("imp",   "Import",     "bring existing app",   ["code-to-design", "stitch-code-to-design", "extract-static-html", "extract-design-md", "upload-to-stitch"]),
    ("des",   "Explore",    "screens & flows",      ["explore-designs", "generate-design", "stitch-loop"]),
    ("ref",   "Refine",     "audit & tweak",        ["design-critique", "edit-design"]),
    ("bld",   "Build",      "ship to code",         ["design-to-code", "react-components", "react-native", "react-vite-dashboard", "shadcn-ui"]),
]
UTILITIES = ["visual-boards", "slide-decks", "remotion", "design-md-util"]

TRIG = {c[0]: c[3] for c in C}
PACK = {c[0]: c[4] for c in C}

ONE = {
    "router": "Entry point that checks Stitch readiness, **previews projects inline**, and ==routes to the right skill==.",
    "enhance-prompt": "Rewrites rough UI ideas into ==Stitch-optimized prompts== with **clear layout and UX detail**.",
    "design-md": "Creates, extracts, updates, or applies ==one DESIGN.md== so Stitch matches **your real brand tokens**.",
    "site-md": "Turns a project brief into a ==SITE.md constitution== defining **routes, sections, and shared nav**.",
    "taste-design": "Generates an opinionated `DESIGN.md` with ==strict typography and calibrated color==.",
    "manage-design-system": "Uploads your local `.stitch/DESIGN.md` and ==applies the theme across Stitch screens==.",
    "code-to-design": "Captures a **running web app** into Stitch as ==editable canvas screens==.",
    "stitch-code-to-design": "Runs the full **3-step migration**: ==HTML snapshot + DESIGN.md + Stitch upload==.",
    "extract-static-html": "Snapshots a running route into ==self-contained static HTML== with **inlined CSS and images**.",
    "extract-design-md": "Scans your frontend source files and writes ==.stitch/DESIGN.md== from **existing styles**.",
    "upload-to-stitch": "Uploads **local HTML, images, or mockups** directly onto ==a Stitch project canvas==.",
    "explore-designs": "Generates **new screens, 2–10 side-by-side variants, or flows** with ==trade-offs and a recommendation==.",
    "generate-design": "Generates new Stitch screens from **text or images**, edits screens, and ==creates design variants==.",
    "stitch-loop": "Builds a **complete multi-page website** from one prompt with ==automated validation==.",
    "design-critique": "Runs a **UX, visual, and accessibility review** and ==pins prioritized findings as canvas comments==.",
    "edit-design": "Makes **targeted tweaks** (copy, spacing, colors, comments) ==without regenerating the screen==.",
    "design-to-code": "Builds a chosen Stitch screen into **your local codebase** using `DESIGN.md` and ==verifies the result==.",
    "react-components": "Converts Stitch screens into ==validated React component systems== with **consistent design tokens**.",
    "react-native": "Converts Stitch designs into ==React Native components== with **StyleSheet and platform code**.",
    "react-vite-dashboard": "Builds a ==React + Vite dashboard== wired with **TanStack Query and DESIGN.md tokens**.",
    "shadcn-ui": "Sets up and builds accessible UI components using ==shadcn/ui primitives==.",
    "visual-boards": "Builds **comparison boards, moodboards, brand kits, or skill maps** and ==places HTML/docs on Stitch==.",
    "slide-decks": "Designs **numbered 16:9 visual presentations** left-to-right on Stitch with ==optional PNG export==.",
    "remotion": "Generates **animated walkthrough videos** of Stitch projects using ==Remotion==.",
    "design-md-util": "Analyzes an existing **Stitch project** and synthesizes ==a semantic DESIGN.md==.",
}

DEF = {k: v.replace("==", "").replace("**", "").replace("`", "") for k, v in ONE.items()}

HOW = {
    "router": ["Verify Stitch MCP auth and CLI readiness.", "Inspect your Stitch projects or @stitch reference.", "Preview inline in chat or hand off to the right workflow skill."],
    "enhance-prompt": ["Identify missing layout, hierarchy, and state details.", "Add concrete UI/UX structure and responsive cues.", "Return a polished prompt ready for Stitch."],
    "design-md": ["Read CSS, Tailwind config, brand guide, or a live URL.", "Synthesize color, type, spacing, and component rules into DESIGN.md.", "Apply the theme across your Stitch project."],
    "site-md": ["Break the product brief into pages, goals, and shared navigation.", "Define section structure for every route.", "Write SITE.md for multi-page Stitch generation."],
    "taste-design": ["Choose calibrated neutral surfaces, accent budgets, and type scale.", "Enforce anti-generic layout and spacing rules.", "Write a high-craft DESIGN.md file."],
    "manage-design-system": ["Read your local .stitch/DESIGN.md file.", "Upload it to the target Stitch project via MCP.", "Apply updated design tokens to selected screens."],
    "code-to-design": ["Capture the rendered DOM and visual layout of your running app.", "Import routes onto a Stitch project as editable screens.", "Preview the imported screens inline in chat."],
    "stitch-code-to-design": ["Call extract-static-html to snapshot the running app.", "Call extract-design-md to extract tokens from source code.", "Call upload-to-stitch to populate a Stitch project."],
    "extract-static-html": ["Load the target localhost or web URL.", "Inline computed CSS, fonts, and image assets.", "Write a portable standalone HTML file."],
    "extract-design-md": ["Scan Tailwind, CSS variables, and theme files in your repo.", "Distill colors, typography, radii, and elevation.", "Write .stitch/DESIGN.md."],
    "upload-to-stitch": ["Validate local HTML, PNG, or mockup files.", "Upload assets to the target Stitch project.", "Place them cleanly on the canvas."],
    "explore-designs": ["Translate your brief and DESIGN.md into 2–10 layout directions.", "Generate screens side by side on the Stitch canvas.", "Preview inline with trade-offs and a recommended pick."],
    "generate-design": ["Send your text prompt or reference image to Stitch.", "Generate new screens or targeted style/density variants.", "Return updated screens on your project."],
    "stitch-loop": ["Read SITE.md and DESIGN.md as the shared constitution.", "Generate each page iteratively while checking navigation consistency.", "Validate links and visual cohesion across all pages."],
    "design-critique": ["Audit screens for UX, visual hierarchy, and accessibility.", "Rank findings by severity.", "Pin actionable feedback directly as canvas comments."],
    "edit-design": ["Read the target screen and any open canvas comments.", "Apply only the requested copy, spacing, or color tweaks.", "Preview the updated screen inline."],
    "design-to-code": ["Read Stitch screen markup, DESIGN.md, and existing repo components.", "Implement clean components matching your frontend stack.", "Visually verify the built UI against the Stitch design."],
    "react-components": ["Fetch Stitch screen markup and design tokens.", "Split repeated patterns into modular React components.", "Validate syntax and token consistency."],
    "react-native": ["Map Stitch layout primitives to View, Text, Pressable, and ScrollView.", "Generate StyleSheet tokens and navigation wiring.", "Verify platform-specific details."],
    "react-vite-dashboard": ["Scaffold a React + Vite dashboard using DESIGN.md tokens.", "Wire data hooks with TanStack Query and loading/error states.", "Verify responsive dashboard panels."],
    "shadcn-ui": ["Configure Tailwind and shadcn/ui component primitives.", "Compose accessible tables, dialogs, and forms.", "Align components to your theme tokens."],
    "visual-boards": ["Split dense comparisons or references into scannable cards.", "Lay out cards left-to-right or upload custom HTML/images onto Stitch.", "Preview the board inline for team comments."],
    "slide-decks": ["Structure the story into numbered 16:9 slide frames.", "Design slides left-to-right on the Stitch canvas.", "Optionally export finished slides as PNGs."],
    "remotion": ["Pull high-res screen renders from your Stitch project.", "Generate a Remotion composition with transitions and zoom pans.", "Render an MP4 walkthrough video."],
    "design-md-util": ["Inspect screens in an existing Stitch project.", "Extract colors, typography, spacing, and component patterns.", "Write a semantic DESIGN.md for engineering handoff."],
}

HOWH = {
    "router": "inline in chat", "enhance-prompt": "polished prompt", "design-md": "DESIGN.md",
    "site-md": "SITE.md", "taste-design": "anti-generic", "manage-design-system": "target Stitch project",
    "code-to-design": "editable screens", "stitch-code-to-design": "extract-static-html",
    "extract-static-html": "Inlined", "extract-design-md": ".stitch/DESIGN.md",
    "upload-to-stitch": "target Stitch project", "explore-designs": "2–10 layout directions",
    "generate-design": "style/density variants", "stitch-loop": "navigation consistency",
    "design-critique": "canvas comments", "edit-design": "only the requested",
    "design-to-code": "Visually verify", "react-components": "modular React components",
    "react-native": "StyleSheet tokens", "react-vite-dashboard": "TanStack Query",
    "shadcn-ui": "accessible tables", "visual-boards": "scannable cards",
    "slide-decks": "numbered 16:9 slide frames", "remotion": "MP4 walkthrough video",
    "design-md-util": "semantic DESIGN.md",
}

WHENL = {
    "router": ["When you want to ==open or preview a Stitch project== → [[router]]", "When you want **new screens or layout options** → [[explore-designs]]", "When you want to **ship a screen to code** → [[design-to-code]]"],
    "enhance-prompt": ["When you only have a **rough 1-line idea** and ==want a stronger Stitch prompt== → [[enhance-prompt]]", "When the prompt is ready to generate → [[explore-designs]]"],
    "design-md": ["When you want Stitch screens to ==match your real brand tokens== → [[design-md]]", "When you want to **restyle existing screens** to a new theme → [[design-md]]"],
    "site-md": ["When planning a ==multi-page website== before generating screens → [[site-md]]", "When feeding a structured spec into [[stitch-loop]] → [[site-md]]"],
    "taste-design": ["When default layouts feel **generic** and ==you want editorial craft== → [[taste-design]]"],
    "manage-design-system": ["When you edited `.stitch/DESIGN.md` locally and ==want to push it to Stitch== → [[manage-design-system]]"],
    "code-to-design": ["When you have a **running web app** and ==want to redesign it in Stitch== → [[code-to-design]]", "When you want an automated HTML + tokens + upload bundle → [[stitch-code-to-design]]"],
    "stitch-code-to-design": ["When migrating a ==full frontend repo and its tokens== into Stitch → [[stitch-code-to-design]]"],
    "extract-static-html": ["When you need a ==standalone HTML snapshot== of a localhost route → [[extract-static-html]]"],
    "extract-design-md": ["When you want to ==scan your codebase for design tokens== → [[extract-design-md]]"],
    "upload-to-stitch": ["When you have **local HTML, images, or mockups** to ==upload to a Stitch project== → [[upload-to-stitch]]"],
    "explore-designs": ["When you want ==2–10 layout directions, flows, or wireframes== before coding → [[explore-designs]]", "When you only need a small tweak on one screen → [[edit-design]]"],
    "generate-design": ["When generating a screen from **text or a reference image** → [[generate-design]]", "When creating ==dark-mode or density variants== → [[generate-design]]"],
    "stitch-loop": ["When building a ==complete multi-page site== from one prompt → [[stitch-loop]]"],
    "design-critique": ["When you want a ==UX, visual, and accessibility audit== pinned as comments → [[design-critique]]", "When you're ready to apply the fixes → [[edit-design]]"],
    "edit-design": ["When you love a screen and only want ==targeted copy, color, or spacing tweaks== → [[edit-design]]", "When applying **teammates' canvas comments** → [[edit-design]]"],
    "design-to-code": ["When shipping an approved Stitch screen ==into your local codebase== → [[design-to-code]]"],
    "react-components": ["When converting Stitch screens into ==validated React components== → [[react-components]]"],
    "react-native": ["When building ==iOS/Android views== from Stitch mobile screens → [[react-native]]"],
    "react-vite-dashboard": ["When building a ==React + Vite analytics or Web3 dashboard== → [[react-vite-dashboard]]"],
    "shadcn-ui": ["When setting up or composing ==accessible shadcn/ui components== → [[shadcn-ui]]"],
    "visual-boards": ["When building a ==skill map, comparison board, moodboard, or brand kit== → [[visual-boards]]", "When placing your own **HTML/docs/images** on a Stitch canvas → [[visual-boards]]"],
    "slide-decks": ["When designing a ==16:9 pitch deck, review, or launch presentation== → [[slide-decks]]"],
    "remotion": ["When creating an ==animated walkthrough video== of Stitch screens → [[remotion]]"],
    "design-md-util": ["When you designed in Stitch first and ==want a DESIGN.md for engineering== → [[design-md-util]]"],
}

EX2 = {
    "router": ("You want to check a Stitch project before editing it.", "Open my BookKeeper Hero Stitch project and preview the latest screens.", ["Checks your Stitch MCP connection.", "Lists projects and loads the canvas nodes.", "Renders an interactive preview inline."], "Live Stitch preview card right in chat."),
    "enhance-prompt": ("You have a vague 5-word idea.", "Enhance this prompt: 'make a billing settings page'.", ["Identifies missing sections and states.", "Adds layout, hierarchy, and UX detail.", "Outputs a Stitch-ready prompt."], "A structured prompt ready for explore-designs."),
    "design-md": ("Your app uses Tailwind and Stitch should match it.", "Extract a DESIGN.md from our frontend styles and apply it to Stitch.", ["Reads Tailwind config and CSS tokens.", "Writes semantic rules into DESIGN.md.", "Applies the theme to your Stitch project."], "Consistent, on-brand Stitch designs."),
    "site-md": ("Planning a 5-page product website.", "Create a SITE.md constitution for our analytics platform.", ["Maps routes, audience goals, and shared nav.", "Defines sections per page.", "Writes SITE.md."], "SITE.md ready for stitch-loop."),
    "taste-design": ("Starting a brand-new product with no brand guide.", "Generate a premium DESIGN.md with strict typography and calibrated colors.", ["Selects type pairing and neutral surfaces.", "Sets strict accent and spacing rules.", "Writes DESIGN.md."], "High-craft DESIGN.md."),
    "manage-design-system": ("You updated .stitch/DESIGN.md locally.", "Upload our design system from .stitch/DESIGN.md and apply it to all screens.", ["Reads local DESIGN.md.", "Uploads to Stitch via MCP.", "Applies theme across screens."], "All screens synced to the new theme."),
    "code-to-design": ("Your app runs on localhost:5173 and needs a refresh.", "Capture http://localhost:5173/dashboard into Stitch.", ["Captures rendered DOM and layout.", "Uploads as an editable screen.", "Previews inline."], "Real product screen on the Stitch canvas."),
    "stitch-code-to-design": ("Migrating a React dashboard repo into Stitch.", "Upload the frontend code at /path/to/dashboard into Stitch project 'Dashboard-2026'.", ["Runs extract-static-html.", "Runs extract-design-md.", "Runs upload-to-stitch."], "Complete Stitch project with screens + DESIGN.md."),
    "extract-static-html": ("Preparing a React page for Stitch upload.", "Extract a static HTML snapshot of http://localhost:3000/profile.", ["Loads localhost route.", "Inlines CSS and images.", "Writes standalone HTML."], "Portable .html snapshot."),
    "extract-design-md": ("Tokens are scattered across CSS and Tailwind.", "Scan /src and extract the design system into .stitch/DESIGN.md.", ["Inspects CSS/Tailwind files.", "Consolidates palette, type, and spacing.", "Writes .stitch/DESIGN.md."], "Clean .stitch/DESIGN.md."),
    "upload-to-stitch": ("Putting a local HTML mockup onto your team's board.", "Upload .stitch/landing_page.html to Stitch project projects/987654321.", ["Validates file and project ID.", "Uploads asset to Stitch.", "Places node on canvas."], "Live asset card on Stitch."),
    "explore-designs": ("Deciding between 3 pricing page layouts.", "Explore 3 desktop pricing page directions for our app in Stitch.", ["Generates 3 distinct layout options.", "Places them side by side.", "Summarizes trade-offs and recommends one."], "Inline preview of 3 Stitch screens."),
    "generate-design": ("Testing dark mode and high-density layouts.", "Generate 3 design variants of the home screen with dark mode and high-density layouts.", ["Sends prompt and variant params.", "Generates 3 screens.", "Returns canvas links."], "3 comparable variants in Stitch."),
    "stitch-loop": ("Building a cohesive 5-page portfolio site.", "Build a 5-page portfolio website with Stitch.", ["Reads SITE.md and DESIGN.md.", "Generates each page in sequence.", "Validates nav and style cohesion."], "5 matching Stitch pages."),
    "design-critique": ("Checking a checkout screen before coding.", "Critique the checkout flow in Stitch for visual hierarchy and accessibility.", ["Audits UX, visuals, and a11y.", "Ranks findings by severity.", "Pins comments on the canvas."], "Prioritized checklist + pinned canvas comments."),
    "edit-design": ("Fixing contrast and shortening CTA copy.", "Apply the contrast comments on the Hero screen and tighten the CTA label.", ["Reads open comment threads.", "Applies only the targeted changes.", "Previews updated screen."], "Polished screen without losing layout."),
    "design-to-code": ("Shipping the approved Hero screen into your repo.", "Implement the BookKeeper Hero Stitch screen in our React app.", ["Reads Stitch screen + DESIGN.md.", "Builds using repo components.", "Verifies against the design."], "Production code ready to ship."),
    "react-components": ("Converting all Stitch screens into React.", "Convert all screens in Stitch project projects/123 to React components.", ["Fetches screen markup and tokens.", "Generates modular React components.", "Validates syntax and tokens."], "Validated React component system."),
    "react-native": ("Building mobile screens for Expo / React Native.", "Convert the Stitch mobile screens to React Native components with theme and navigation.", ["Translates primitives to React Native.", "Creates StyleSheet tokens.", "Wires navigation."], "Production React Native screens."),
    "react-vite-dashboard": ("Shipping a live analytics dashboard.", "Build a responsive React Vite dashboard from this Stitch screen using our DESIGN.md.", ["Scaffolds Vite + React panels.", "Wires TanStack Query hooks.", "Applies DESIGN.md tokens."], "Interactive Vite dashboard."),
    "shadcn-ui": ("Adding a sortable data table.", "Set up shadcn/ui and build a data table with sorting and filtering.", ["Configures shadcn/ui primitives.", "Builds sortable, filterable table.", "Matches theme variables."], "Accessible shadcn/ui components."),
    "visual-boards": ("Sharing a skill map or architecture comparison.", "Create a visual board in Stitch comparing our 3 architecture options.", ["Splits content into scannable cards.", "Lays out cards on the canvas.", "Previews inline."], "Commentable Stitch visual board."),
    "slide-decks": ("Presenting a Q1 redesign to stakeholders.", "Design an 8-slide 16:9 launch deck in Stitch showcasing our new onboarding flow.", ["Structures 8 numbered 16:9 frames.", "Designs slides left-to-right.", "Previews deck."], "Cohesive 16:9 slide deck."),
    "remotion": ("Creating a demo video of your Stitch screens.", "Generate a walkthrough video of Stitch project projects/456.", ["Pulls screen renders from Stitch.", "Builds Remotion transitions and zooms.", "Renders MP4."], "Shareable MP4 walkthrough video."),
    "design-md-util": ("Handing off a Stitch exploration to engineering.", "Analyze Stitch project projects/123 and generate a DESIGN.md.", ["Inspects screens in Stitch.", "Extracts palette, type, and layout rules.", "Writes semantic DESIGN.md."], "Engineering-ready DESIGN.md."),
}

FLOWS = {
    "router": [["stitch-plugin", "checks MCP + CLI", "previews project", "routes to skill"]],
    "enhance-prompt": [["rough idea", "adds UX structure", "polished prompt", "[[explore-designs]]"]],
    "design-md": [["CSS / brand guide", "extracts tokens", "writes `DESIGN.md`", "applies to Stitch"]],
    "site-md": [["product brief", "maps routes + nav", "writes `SITE.md`", "[[stitch-loop]]"]],
    "taste-design": [["aesthetic brief", "calibrated tokens", "writes `DESIGN.md`", "[[manage-design-system]]"]],
    "manage-design-system": [["`.stitch/DESIGN.md`", "uploads via MCP", "applies theme to screens"]],
    "code-to-design": [["running localhost app", "captures DOM + styles", "imports to Stitch canvas", "[[explore-designs]]"]],
    "stitch-code-to-design": [["frontend repo", "[[extract-static-html]]", "[[extract-design-md]]", "[[upload-to-stitch]]"]],
    "extract-static-html": [["running URL", "inlines CSS + images", "standalone `.html`", "[[upload-to-stitch]]"]],
    "extract-design-md": [["`/src` theme files", "scans tokens", "`.stitch/DESIGN.md`", "[[manage-design-system]]"]],
    "upload-to-stitch": [["local HTML / PNG", "uploads via MCP", "canvas node", "[[design-critique]]"]],
    "explore-designs": [["brief + `DESIGN.md`", "2–10 variants on canvas", "trade-offs + pick", "[[design-critique]]"]],
    "generate-design": [["prompt / image", "generates variants", "Stitch screens", "[[react-components]]"]],
    "stitch-loop": [["`SITE.md` + `DESIGN.md`", "generates each page", "validates links + nav", "[[design-to-code]]"]],
    "design-critique": [["Stitch screens", "UX + visual + a11y audit", "pins canvas comments", "[[edit-design]]"]],
    "edit-design": [["screen + comments", "targeted edits only", "inline preview", "[[design-to-code]]"]],
    "design-to-code": [["Stitch screen + `DESIGN.md`", "maps to repo components", "visual verification"]],
    "react-components": [["Stitch project", "splits modular components", "token validation"]],
    "react-native": [["mobile Stitch screens", "View/StyleSheet mapping", "React Native app"]],
    "react-vite-dashboard": [["Stitch dashboard", "Vite + TanStack Query", "interactive dashboard"]],
    "shadcn-ui": [["UI requirement", "shadcn/ui primitives", "accessible components"]],
    "visual-boards": [["notes / HTML / images", "multi-card Stitch grid", "inline board preview"]],
    "slide-decks": [["narrative outline", "numbered 16:9 frames", "optional PNG export"]],
    "remotion": [["Stitch screens", "Remotion transitions", "MP4 walkthrough video"]],
    "design-md-util": [["Stitch project", "extracts visual rules", "semantic `DESIGN.md`", "[[design-to-code]]"]],
}

CALLS = {
    "stitch-code-to-design": [("extract-static-html", "inline HTML snapshot"), ("extract-design-md", "extract repo tokens"), ("upload-to-stitch", "upload to Stitch")],
    "stitch-loop": [("site-md", "multi-page constitution"), ("generate-design", "generate each screen")],
}

ROUTE_PICKS = [
    ["want new screens or variants?", "[[explore-designs]]"],
    ["have a running app to redesign?", "[[code-to-design]]"],
    ["want UX & a11y feedback?", "[[design-critique]]"],
    ["want small tweaks on a screen?", "[[edit-design]]"],
    ["ready to ship screen to code?", "[[design-to-code]]"],
    ["need a board or slide deck?", "[[visual-boards]] [[slide-decks]]"],
]
ROUTE_WORDS = [
    ["\"extract our Tailwind tokens\"", "[[design-md]]"],
    ["\"capture localhost:3000\"", "[[code-to-design]]"],
    ["\"show 3 pricing layouts\"", "[[explore-designs]]"],
    ["\"audit this flow for a11y\"", "[[design-critique]]"],
    ["\"build this screen in React\"", "[[design-to-code]]"],
]

GET = {
    "router": "Live Stitch preview or direct hand-off to the right skill",
    "enhance-prompt": "A detailed, Stitch-ready UI prompt",
    "design-md": "DESIGN.md synced to your Stitch project",
    "site-md": "SITE.md sitemap and section constitution",
    "taste-design": "An opinionated, high-craft DESIGN.md",
    "manage-design-system": "Updated Stitch screens matching your theme",
    "code-to-design": "Editable Stitch screens captured from your running app",
    "stitch-code-to-design": "A populated Stitch project with screens and DESIGN.md",
    "extract-static-html": "A self-contained HTML file with inlined CSS and images",
    "extract-design-md": ".stitch/DESIGN.md extracted from your source code",
    "upload-to-stitch": "Local HTML, images, or mockups placed on the Stitch canvas",
    "explore-designs": "2–10 side-by-side layout options with trade-offs",
    "generate-design": "Generated screens or dark/density variants in Stitch",
    "stitch-loop": "A cohesive multi-page website in Stitch",
    "design-critique": "Prioritized UX/visual/a11y feedback pinned as canvas comments",
    "edit-design": "Targeted visual or copy updates without regenerating",
    "design-to-code": "Production frontend code verified against Stitch",
    "react-components": "Validated, modular React components",
    "react-native": "React Native screens with StyleSheet and navigation",
    "react-vite-dashboard": "A React + Vite + TanStack Query dashboard",
    "shadcn-ui": "Accessible shadcn/ui components wired to your theme",
    "visual-boards": "A scannable multi-card board on the Stitch canvas",
    "slide-decks": "Numbered 16:9 presentation slides (with optional PNGs)",
    "remotion": "An animated MP4 walkthrough video of your Stitch project",
    "design-md-util": "A semantic DESIGN.md reverse-engineered from Stitch",
}

NEXT = {
    "router": "explore-designs, edit-design, design-critique or design-to-code",
    "enhance-prompt": "explore-designs or generate-design",
    "design-md": "explore-designs or design-to-code",
    "site-md": "stitch-loop",
    "taste-design": "manage-design-system, then generate-design",
    "manage-design-system": "generate-design or design-critique",
    "code-to-design": "explore-designs, design-critique or edit-design",
    "stitch-code-to-design": "generate-design or design-critique",
    "extract-static-html": "upload-to-stitch",
    "extract-design-md": "manage-design-system",
    "upload-to-stitch": "design-critique or edit-design",
    "explore-designs": "design-critique, edit-design or design-to-code",
    "generate-design": "design-critique or react-components",
    "stitch-loop": "design-critique, then design-to-code",
    "design-critique": "edit-design",
    "edit-design": "design-to-code or react-components",
    "design-to-code": "Done. Ship it",
    "react-components": "shadcn-ui",
    "react-native": "remotion",
    "react-vite-dashboard": "shadcn-ui",
    "shadcn-ui": "design-to-code",
    "visual-boards": "slide-decks or design-critique",
    "slide-decks": "visual-boards",
    "remotion": "slide-decks",
    "design-md-util": "design-to-code or react-components",
}

STAGEX = {
    "found": {"for": "Sets up **prompts, design tokens (`DESIGN.md`), and site specs** so ==every generated screen starts on-brand==.", "run": "Start with `design-md` or `enhance-prompt`."},
    "imp":   {"for": "Brings your **existing running app, local HTML, or mockups** into Stitch so ==redesigns start from your real product==.", "run": "Use `code-to-design` for a live app or `upload-to-stitch` for files."},
    "des":   {"for": "Generates **new screens, layout variants, and multi-page sites** on the Stitch canvas so ==you can compare directions before coding==.", "run": "Use `explore-designs` for 2–10 options or `stitch-loop` for full sites."},
    "ref":   {"for": "Audits screens for **UX, visual craft, and accessibility** and applies ==surgical edits without regenerating==.", "run": "Run `design-critique` first, then `edit-design`."},
    "bld":   {"for": "Turns approved Stitch screens into **production React, React Native, Vite, or shadcn/ui code**.", "run": "Use `design-to-code` for any repo stack or a specialized `stitch-build` skill."},
}

STAGE_WHEN = {
    "found": ["When your idea is **rough** → [[enhance-prompt]]", "When you need **brand tokens** in Stitch → [[design-md]]", "When planning a **multi-page site** → [[site-md]]", "When you want **anti-generic craft** → [[taste-design]]", "When syncing local `.stitch/DESIGN.md` → [[manage-design-system]]"],
    "imp":   ["When capturing a **running localhost app** → [[code-to-design]]", "When running the **3-step repo migration** → [[stitch-code-to-design]]", "When snapshotting **standalone HTML** → [[extract-static-html]]", "When scanning `/src` for tokens → [[extract-design-md]]", "When uploading **local files/mockups** → [[upload-to-stitch]]"],
    "des":   ["When comparing **2–10 layout options** → [[explore-designs]]", "When generating from **text/images** → [[generate-design]]", "When building a **full multi-page site** → [[stitch-loop]]"],
    "ref":   ["When you want a **UX, visual & a11y audit** → [[design-critique]]", "When making **targeted tweaks or applying comments** → [[edit-design]]"],
    "bld":   ["When shipping into **any existing repo** → [[design-to-code]]", "When generating **React components** → [[react-components]]", "When targeting **React Native** → [[react-native]]", "When building a **Vite + TanStack dashboard** → [[react-vite-dashboard]]", "When composing **shadcn/ui** → [[shadcn-ui]]"],
}

STAGE_EX2 = {
    "found": ("Stitch keeps guessing your colors and fonts.", "Extract a DESIGN.md from our Tailwind config and apply it to Stitch.", ["Scans your theme files.", "Writes semantic DESIGN.md.", "Applies tokens to your Stitch project."], "On-brand Stitch generations."),
    "imp":   ("Your app is running on localhost:5173 and needs a redesign.", "Capture http://localhost:5173/dashboard into Stitch.", ["Captures the live page.", "Imports it as an editable screen.", "Previews inline."], "Editable Stitch screen of your real app."),
    "des":   ("You want 3 layout directions for a pricing page.", "Explore 3 desktop pricing page directions in Stitch.", ["Generates 3 distinct variants.", "Places them side by side.", "Summarizes trade-offs."], "3 clickable Stitch screens."),
    "ref":   ("A screen works but needs a UX check and contrast fixes.", "Critique the checkout screen, then apply the top contrast fixes.", ["Pins UX & a11y findings as comments.", "Applies only the targeted fixes.", "Previews the result."], "Polished screen ready for code."),
    "bld":   ("Your Stitch screen is approved and ready to ship.", "Implement the approved Stitch screen in our React codebase.", ["Reads Stitch markup + DESIGN.md.", "Maps onto repo components.", "Verifies visually."], "Production code in your repo."),
}

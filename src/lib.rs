//! Create Deco by talrey (CC0), commit 0863b77. Standalone Horizon native mod using `physblock::api`.

use mod_api::{
    self, BlockPart, BlockState, BlockUpdateFlags, Direction, Hooks, HostSide, Identifier,
    InteractionResult, ItemPart, LivingRef, RandomSource, RegisterTextureAtlasesEvent, Registrar,
    RegistrationContext, ServerHost, SoundSource, SupportType, TextureAtlasRegistration,
};
use physblock::api::{
    self, Axis, State,
    kinetics::{KineticBlock, Part, Shape},
};

const METALS: [&str; 6] = ["andesite", "zinc", "copper", "brass", "iron", "industrial_iron"];
const COIN_METALS: [&str; 7] = ["zinc", "copper", "brass", "iron", "industrial_iron", "gold", "netherite"];
const DYE_COLORS: [&str; 16] = [
    "white", "orange", "magenta", "light_blue", "yellow", "lime", "pink", "gray",
    "light_gray", "cyan", "purple", "blue", "brown", "green", "red", "black",
];
const DECALS: [&str; 20] = [
    "warning", "creeper", "skull", "flow", "ice", "radioactive",
    "top_left", "up", "top_right", "left", "cross", "right", "down_left", "down", "down_right",
    "fluid", "fire", "electrical", "fire_diamond", "no_entry",
];

#[derive(Default)]
struct CreateDeco;

#[mod_api::horizon_mod]
impl Hooks for CreateDeco {
    fn register_texture_atlases(&self, _cx: &RegistrationContext, event: &mut RegisterTextureAtlasesEvent<'_>) {
        let id = Identifier::parse("createdeco:deco_ctm").expect("literal atlas ID");
        event.atlases.push(TextureAtlasRegistration { atlas: id.clone(), definition: id });
    }

    fn register(&self, r: &mut dyn Registrar, _cx: &RegistrationContext) {
        for metal in ["andesite", "zinc", "brass", "industrial_iron"] {
            for kind in ["door", "trapdoor"] {
                let key = r.block_key(&format!("createdeco:{metal}_{kind}"));
                r.block_part(key, Opens);
            }
        }
        for metal in METALS {
            api::register_pillar(r, &format!("createdeco:{metal}_sheet_metal"));

            let hull_key = r.block_key(&format!("createdeco:{metal}_hull"));
            r.block_part(hull_key, Hull);

            api::wrench::on_use(&format!("createdeco:{metal}_mesh_fence"), |host, u| {
                let up = u.state.get("up") != Some("true");
                let Some(b) = host.block_state_id(&u.state.with("up", word(up))) else { return false };
                let _ = u.level.set_block(host, u.pos, b, BlockUpdateFlags::CLIENTS | BlockUpdateFlags::NEIGHBORS);
                wrench_sound(host, u.level, u.pos);
                true
            });

            for color in ["yellow", "red", "green", "blue"] {
                let id: &'static str = format!("createdeco:{color}_{metal}_lamp").leak();
                let key = r.block_key(id);
                r.block_part(key, Lamp);
                api::wrench::allow(id);
            }

            // Catwalk + encased shaft/pipe/glass-pipe
            let cw_id: &'static str = format!("createdeco:{metal}_catwalk").leak();
            let cw_shaft: &'static str = format!("createdeco:{metal}_catwalk_encased_shaft").leak();
            let cw_pipe: &'static str = format!("createdeco:{metal}_catwalk_encased_pipe").leak();
            let cw_gpipe: &'static str = format!("createdeco:{metal}_catwalk_encased_glass_pipe").leak();
            let cw_key = r.block_key(cw_id);
            r.block_part(cw_key, Catwalk { metal });
            api::wrench::allow(cw_id);

            KineticBlock::new(cw_shaft)
                .shape(|s| Shape::through(if s.get("horizontal_axis") == Some("z") { Axis::Z } else { Axis::X }))
                .part(Part::along_axis("create:block/shaft"))
                .register(r);
            api::encasing::shaft(cw_id, cw_shaft, Some(cw_id));
            api::wrench::on_use(cw_shaft, |host, u| {
                let next_axis = if u.state.get("horizontal_axis") == Some("z") { "x" } else { "z" };
                let Some(b) = host.block_state_id(&u.state.with("horizontal_axis", next_axis)) else { return false };
                let _ = u.level.set_block(host, u.pos, b, BlockUpdateFlags::CLIENTS | BlockUpdateFlags::NEIGHBORS);
                wrench_sound(host, u.level, u.pos);
                true
            });

            api::fluids::register_encased_pipe(cw_pipe);
            api::wrench::on_use(cw_pipe, move |host, u| {
                let axis = if u.state.is("east") || u.state.is("west") { "x" } else { "z" };
                let wl = word(u.state.is("waterlogged"));
                let Some(b) = host.block_state_id(&format!("{cw_gpipe}[axis={axis},waterlogged={wl}]")) else { return false };
                let _ = u.level.set_block(host, u.pos, b, BlockUpdateFlags::CLIENTS | BlockUpdateFlags::NEIGHBORS);
                wrench_sound(host, u.level, u.pos);
                true
            });
            api::fluids::register_encased_pipe(cw_gpipe);
            api::wrench::on_use(cw_gpipe, move |host, u| {
                let ax = u.state.get("axis").unwrap_or("x");
                let wl = word(u.state.is("waterlogged"));
                let (e, w, n, s) = if ax == "x" { ("true", "true", "false", "false") } else { ("false", "false", "true", "true") };
                let Some(b) = host.block_state_id(&format!("{cw_pipe}[down=false,east={e},north={n},south={s},up=false,waterlogged={wl},west={w}]")) else { return false };
                let _ = u.level.set_block(host, u.pos, b, BlockUpdateFlags::CLIENTS | BlockUpdateFlags::NEIGHBORS);
                wrench_sound(host, u.level, u.pos);
                true
            });

            // Catwalk Stairs
            let st_id: &'static str = format!("createdeco:{metal}_catwalk_stairs").leak();
            let st_key = r.block_key(st_id);
            r.block_part(st_key, CatwalkStairs { metal });
            api::wrench::allow(st_id);

            // Catwalk Railing
            let rl_id: &'static str = format!("createdeco:{metal}_catwalk_railing").leak();
            let rl_key = r.block_key(rl_id);
            r.block_part(rl_key, CatwalkRailing);
            api::wrench::on_use(rl_id, |host, u| {
                let n = u.state.is("north");
                let e = u.state.is("east");
                let s = u.state.is("south");
                let w = u.state.is("west");
                let next = u.state.with("north", word(w));
                let next = State::new(&next).with("east", word(n));
                let next = State::new(&next).with("south", word(e));
                let next = State::new(&next).with("west", word(s));
                let Some(b) = host.block_state_id(&next) else { return false };
                let _ = u.level.set_block(host, u.pos, b, BlockUpdateFlags::CLIENTS | BlockUpdateFlags::NEIGHBORS);
                wrench_sound(host, u.level, u.pos);
                true
            });

            // Support + encased shaft/pipe
            let sup_id: &'static str = format!("createdeco:{metal}_support").leak();
            let sup_shaft: &'static str = format!("createdeco:{metal}_support_encased_shaft").leak();
            let sup_pipe: &'static str = format!("createdeco:{metal}_support_encased_pipe").leak();
            let sup_key = r.block_key(sup_id);
            r.block_part(sup_key, Support { metal });
            api::wrench::allow(sup_id);

            KineticBlock::new(sup_shaft)
                .part(Part::along_axis("create:block/shaft"))
                .register(r);
            api::encasing::shaft(sup_id, sup_shaft, Some(sup_id));

            api::fluids::register_encased_pipe(sup_pipe);
            api::wrench::on_use(sup_pipe, |host, u| {
                let next = u.state.with("window", word(!u.state.is("window")));
                let Some(b) = host.block_state_id(&next) else { return false };
                let _ = u.level.set_block(host, u.pos, b, BlockUpdateFlags::CLIENTS | BlockUpdateFlags::NEIGHBORS);
                wrench_sound(host, u.level, u.pos);
                true
            });

            // Support Wedge
            let wdg_id: &'static str = format!("createdeco:{metal}_support_wedge").leak();
            let wdg_key = r.block_key(wdg_id);
            r.block_part(wdg_key, SupportWedge);
            api::wrench::allow(wdg_id);
        }

        // Decals
        for decal in DECALS {
            let id: &'static str = format!("createdeco:decal_{decal}").leak();
            let key = r.block_key(id);
            r.block_part(key, FaceAttached);
            api::wrench::allow(id);
        }

        // Dyed Placards (all DyeColors except white)
        for color in DYE_COLORS {
            if color == "white" { continue; }
            let id: &'static str = format!("createdeco:{color}_placard").leak();
            let key = r.block_key(id);
            r.block_part(key, FaceAttached);
            api::wrench::allow(id);
        }

        // Shipping Containers (16 colors)
        for color in DYE_COLORS {
            let id: &'static str = format!("createdeco:{color}_shipping_container").leak();
            let key = r.block_key(id);
            r.block_part(key, ShippingContainer);
            api::wrench::allow(id);
        }

        // Coins & Coin Stacks (7 metals)
        for metal in COIN_METALS {
            let id: &'static str = format!("createdeco:{metal}_coinstack").leak();
            let bkey = r.block_key(id);
            r.block_part(bkey, CoinStackBlock);
            let ikey = r.item_key(id);
            r.item_part(ikey, CoinStackItem { block_id: id });
        }
    }
}

fn dir_vec(d: Direction) -> [i32; 3] {
    match d {
        Direction::Down => [0, -1, 0],
        Direction::Up => [0, 1, 0],
        Direction::North => [0, 0, -1],
        Direction::South => [0, 0, 1],
        Direction::West => [-1, 0, 0],
        Direction::East => [1, 0, 0],
    }
}

fn opposite(d: Direction) -> Direction {
    match d {
        Direction::Down => Direction::Up,
        Direction::Up => Direction::Down,
        Direction::North => Direction::South,
        Direction::South => Direction::North,
        Direction::West => Direction::East,
        Direction::East => Direction::West,
    }
}

fn dir_name(d: Direction) -> &'static str {
    match d {
        Direction::Down => "down",
        Direction::Up => "up",
        Direction::North => "north",
        Direction::South => "south",
        Direction::West => "west",
        Direction::East => "east",
    }
}

fn horiz_from_yaw(yaw: f32) -> Direction {
    let q = ((yaw * 4.0 / 360.0) + 0.5).floor() as i32 & 3;
    match q {
        0 => Direction::South,
        1 => Direction::West,
        2 => Direction::North,
        _ => Direction::East,
    }
}

fn add(a: [i32; 3], b: [i32; 3]) -> [i32; 3] {
    [a[0] + b[0], a[1] + b[1], a[2] + b[2]]
}

fn sub(a: [i32; 3], b: [i32; 3]) -> [i32; 3] {
    [a[0] - b[0], a[1] - b[1], a[2] - b[2]]
}

fn word(on: bool) -> &'static str {
    if on { "true" } else { "false" }
}

fn points(s: &str) -> Direction {
    State::new(s).facing().unwrap_or(Direction::Up)
}

fn wrench_sound(host: &mut dyn ServerHost, level: mod_api::LevelRef, pos: [i32; 3]) {
    let at = [pos[0] as f64 + 0.5, pos[1] as f64 + 0.5, pos[2] as f64 + 0.5];
    let pitch = 0.5 + (api::rand() as f32) * 0.5;
    api::play_sound(host, level, "create:wrench_rotate", at, SoundSource::Blocks, 1.0, pitch);
}

fn shrink_hand(host: &mut dyn ServerHost, click: &mod_api::BlockClick<'_>) {
    let Some(player) = host.player(click.player) else { return };
    if player.is_creative(&*host).unwrap_or(false) {
        return;
    }
    if let Some(stack) = click.stack {
        let _ = LivingRef::new(player.entity()).set_hand_item(host, click.hand, stack.clone().shrink(1));
    }
}

fn is_support(state_str: &str) -> bool {
    let id = State::new(state_str).id();
    id.starts_with("createdeco:") && id.ends_with("_support")
}

/// Doors and trapdoors that a hand opens too, with the sounds of iron ones.
struct Opens;

#[mod_api::horizon_part]
impl BlockPart for Opens {
    fn use_without_item(&self, host: &mut dyn ServerHost, e: &mut mod_api::UseWithoutItemEvent<'_>) -> Option<InteractionResult> {
        let s = host.block_state_string(e.state)?;
        let level = api::level_of(host, host.dimension())?;
        let st = State::new(&s);
        let open = !st.is("open");
        let b = host.block_state_id(&st.with("open", word(open)))?;
        let _ = level.set_block(host, e.click.pos, b, BlockUpdateFlags::CLIENTS);
        let kind = if s.contains("_trapdoor") { "trapdoor" } else { "door" };
        let sound = format!("minecraft:block.iron_{kind}.{}", if open { "open" } else { "close" });
        let pitch = 0.9 + level.random(&*host).map(|mut r| r.next_float()).unwrap_or(0.5) * 0.1;
        let at = [e.click.pos[0] as f64 + 0.5, e.click.pos[1] as f64 + 0.5, e.click.pos[2] as f64 + 0.5];
        api::play_sound(host, level, &sound, at, SoundSource::Blocks, 1.0, pitch);
        Some(InteractionResult::Success)
    }
}

/// `HullBlock`: its front goes to the clicked block.
struct Hull;

#[mod_api::horizon_part]
impl BlockPart for Hull {
    fn state_for_placement(&self, level: &dyn mod_api::LevelHost, e: &mut mod_api::StateForPlacementEvent<'_>) -> Option<Option<BlockState>> {
        let cur = level.state_string(e.state)?;
        let s = State::new(&cur).with("facing", dir_name(opposite(e.context.face)));
        level.block_state_id(&s).map(Some)
    }
}

/// `CageLampBlock`: lit by the block it hangs on, inverted on click.
struct Lamp;

#[mod_api::horizon_part]
impl BlockPart for Lamp {
    fn state_for_placement(&self, level: &dyn mod_api::LevelHost, e: &mut mod_api::StateForPlacementEvent<'_>) -> Option<Option<BlockState>> {
        let c = &e.context;
        let pos = [c.pos.x, c.pos.y, c.pos.z];
        let d = c.face;
        if level.face_sturdy(sub(pos, dir_vec(d)), api::block_face(d), SupportType::Center) == Some(false) {
            return Some(None);
        }
        let cur = level.state_string(e.state)?;
        let s = State::new(&cur).with("facing", dir_name(d));
        let s = State::new(&s).with("waterlogged", word(api::placed_in_water(level, pos)));
        level.block_state_id(&s).map(Some)
    }

    fn can_survive(&self, level: &dyn mod_api::LevelHost, e: &mut mod_api::CanSurviveEvent) -> Option<bool> {
        let cur = level.state_string(e.state)?;
        let d = points(&cur);
        let pos = [e.pos.x, e.pos.y, e.pos.z];
        Some(level.face_sturdy(sub(pos, dir_vec(d)), api::block_face(d), SupportType::Center) != Some(false))
    }

    fn update_shape(&self, level: &mut dyn mod_api::LevelTicksHost, e: &mut mod_api::UpdateShapeEvent) -> Option<BlockState> {
        let cur = level.state_string(e.state)?;
        let d = points(&cur);
        let pos = [e.pos.x, e.pos.y, e.pos.z];
        let held = level.face_sturdy(sub(pos, dir_vec(d)), api::block_face(d), SupportType::Center) != Some(false);
        if held { None } else { level.block_state_id("minecraft:air") }
    }

    fn neighbor_changed(&self, level: &mut dyn mod_api::LevelTicksHost, e: &mut mod_api::NeighborChangedEvent) {
        let Some(s) = level.state_string(e.state) else { return };
        let st = State::new(&s);
        let pos = [e.pos.x, e.pos.y, e.pos.z];
        let back = opposite(points(&s));
        let lit = st.is("inverted") ^ (level.signal(sub(pos, dir_vec(points(&s))), back) > 0);
        if lit != st.is("lit") {
            let _ = level.schedule_block_tick(pos, e.state.block(), 0);
        }
    }

    fn tick_block(&self, level: &mut dyn mod_api::LevelWriteHost, e: &mut mod_api::TickBlockEvent) -> mod_api::Flow {
        let Some(s) = level.state_string(e.state) else { return mod_api::Flow::Continue };
        let st = State::new(&s);
        let pos = [e.pos.x, e.pos.y, e.pos.z];
        let back = opposite(points(&s));
        let lit = st.is("inverted") ^ (level.signal(sub(pos, dir_vec(points(&s))), back) > 0);
        if let Some(b) = level.block_state_id(&st.with("lit", word(lit))) {
            let _ = level.set_block(pos, b, BlockUpdateFlags::CLIENTS | BlockUpdateFlags::NEIGHBORS);
        }
        mod_api::Flow::Cancel
    }

    fn use_without_item(&self, host: &mut dyn ServerHost, e: &mut mod_api::UseWithoutItemEvent<'_>) -> Option<InteractionResult> {
        let s = host.block_state_string(e.state)?;
        let st = State::new(&s);
        let level = api::level_of(host, host.dimension())?;
        let pos = e.click.pos;
        let d = points(&s);
        let back = opposite(d);
        let inverted = !st.is("inverted");
        let powered = level.signal(&*host, sub(pos, dir_vec(d)), back).unwrap_or(0) > 0;
        let next = State::new(&st.with("inverted", word(inverted))).with("lit", word(inverted ^ powered));
        if let Some(b) = host.block_state_id(&next) {
            let _ = level.set_block(host, pos, b, BlockUpdateFlags::CLIENTS | BlockUpdateFlags::NEIGHBORS);
        }
        let at = [pos[0] as f64 + 0.5, pos[1] as f64 + 0.5, pos[2] as f64 + 0.5];
        api::play_sound(host, level, "minecraft:block.comparator.click", at, SoundSource::Blocks, 0.3, if inverted { 0.6 } else { 0.5 });
        Some(InteractionResult::Consume)
    }
}

/// `CatwalkBlock`: `bottom=true` over a support; right-click with shaft/fluid_pipe to encase.
struct Catwalk {
    metal: &'static str,
}

#[mod_api::horizon_part]
impl BlockPart for Catwalk {
    fn state_for_placement(&self, level: &dyn mod_api::LevelHost, e: &mut mod_api::StateForPlacementEvent<'_>) -> Option<Option<BlockState>> {
        let pos = [e.context.pos.x, e.context.pos.y, e.context.pos.z];
        let below = level.block_state([pos[0], pos[1] - 1, pos[2]]).and_then(|b| level.state_string(b)).unwrap_or_default();
        let cur = level.state_string(e.state)?;
        let s = State::new(&cur).with("bottom", word(is_support(&below)));
        let s = State::new(&s).with("waterlogged", word(api::placed_in_water(level, pos)));
        level.block_state_id(&s).map(Some)
    }

    fn update_shape(&self, level: &mut dyn mod_api::LevelTicksHost, e: &mut mod_api::UpdateShapeEvent) -> Option<BlockState> {
        let pos = [e.pos.x, e.pos.y, e.pos.z];
        let below = level.block_state([pos[0], pos[1] - 1, pos[2]]).and_then(|b| level.state_string(b)).unwrap_or_default();
        let cur = level.state_string(e.state)?;
        let want = is_support(&below);
        if State::new(&cur).is("bottom") != want {
            return level.block_state_id(&State::new(&cur).with("bottom", word(want)));
        }
        None
    }

    fn use_item_on(&self, host: &mut dyn ServerHost, e: &mut mod_api::UseItemOnEvent<'_>) -> Option<InteractionResult> {
        let held = e.click.stack?.item().id(&*host);
        let cur = host.block_state_string(e.state)?;
        let st = State::new(&cur);
        let level = api::level_of(host, host.dimension())?;
        let wl = word(st.is("waterlogged"));
        let bot = word(st.is("bottom"));
        if held == "create:shaft" {
            let axis = if e.click.hit.face[2] != 0 { "z" } else { "x" };
            let target = format!("createdeco:{}_catwalk_encased_shaft[bottom={bot},horizontal_axis={axis},waterlogged={wl}]", self.metal);
            let b = host.block_state_id(&target)?;
            let _ = level.set_block(host, e.click.pos, b, BlockUpdateFlags::CLIENTS | BlockUpdateFlags::NEIGHBORS);
            shrink_hand(host, &e.click);
            let at = [e.click.pos[0] as f64 + 0.5, e.click.pos[1] as f64 + 0.5, e.click.pos[2] as f64 + 0.5];
            api::play_sound(host, level, "minecraft:block.netherite_block.hit", at, SoundSource::Blocks, 0.5, 1.25);
            return Some(InteractionResult::Success);
        }
        if held == "create:fluid_pipe" {
            let target = format!("createdeco:{}_catwalk_encased_pipe[down=false,east=true,north=false,south=false,up=false,waterlogged={wl},west=true]", self.metal);
            let b = host.block_state_id(&target)?;
            let _ = level.set_block(host, e.click.pos, b, BlockUpdateFlags::CLIENTS | BlockUpdateFlags::NEIGHBORS);
            shrink_hand(host, &e.click);
            let at = [e.click.pos[0] as f64 + 0.5, e.click.pos[1] as f64 + 0.5, e.click.pos[2] as f64 + 0.5];
            api::play_sound(host, level, "minecraft:block.netherite_block.hit", at, SoundSource::Blocks, 0.5, 1.25);
            return Some(InteractionResult::Success);
        }
        None
    }
}

/// `CatwalkStairBlock`: faces opposite horizontal look; click with matching railing to attach left/right rail.
struct CatwalkStairs {
    metal: &'static str,
}

#[mod_api::horizon_part]
impl BlockPart for CatwalkStairs {
    fn state_for_placement(&self, level: &dyn mod_api::LevelHost, e: &mut mod_api::StateForPlacementEvent<'_>) -> Option<Option<BlockState>> {
        let pos = [e.context.pos.x, e.context.pos.y, e.context.pos.z];
        let facing = opposite(horiz_from_yaw(e.context.yaw));
        let cur = level.state_string(e.state)?;
        let s = State::new(&cur).with("facing", dir_name(facing));
        let s = State::new(&s).with("waterlogged", word(api::placed_in_water(level, pos)));
        level.block_state_id(&s).map(Some)
    }

    fn use_item_on(&self, host: &mut dyn ServerHost, e: &mut mod_api::UseItemOnEvent<'_>) -> Option<InteractionResult> {
        let held = e.click.stack?.item().id(&*host);
        let want_rail = format!("createdeco:{}_catwalk_railing", self.metal);
        if held != want_rail {
            return None;
        }
        let cur = host.block_state_string(e.state)?;
        let st = State::new(&cur);
        let dir = st.facing().unwrap_or(Direction::North);
        let xpos = e.click.hit.point[0] - e.click.pos[0] as f64 - 0.5;
        let zpos = e.click.hit.point[2] - e.click.pos[2] as f64 - 0.5;
        let left = match dir {
            Direction::North => xpos > 0.0,
            Direction::South => xpos < 0.0,
            Direction::East => zpos > 0.0,
            Direction::West => zpos < 0.0,
            _ => false,
        };
        let prop = if left { "railing_left" } else { "railing_right" };
        if st.is(prop) {
            return None;
        }
        let level = api::level_of(host, host.dimension())?;
        let b = host.block_state_id(&st.with(prop, "true"))?;
        let _ = level.set_block(host, e.click.pos, b, BlockUpdateFlags::CLIENTS | BlockUpdateFlags::NEIGHBORS);
        shrink_hand(host, &e.click);
        let at = [e.click.pos[0] as f64 + 0.5, e.click.pos[1] as f64 + 0.5, e.click.pos[2] as f64 + 0.5];
        api::play_sound(host, level, "minecraft:block.netherite_block.place", at, SoundSource::Blocks, 1.0, 0.8);
        Some(InteractionResult::Success)
    }
}

/// `CatwalkRailingBlock`: places on player's horizontal look edge; clicking with same railing adds nearest missing edge.
struct CatwalkRailing;

#[mod_api::horizon_part]
impl BlockPart for CatwalkRailing {
    fn state_for_placement(&self, level: &dyn mod_api::LevelHost, e: &mut mod_api::StateForPlacementEvent<'_>) -> Option<Option<BlockState>> {
        let pos = [e.context.pos.x, e.context.pos.y, e.context.pos.z];
        let facing = horiz_from_yaw(e.context.yaw);
        let cur = level.state_string(e.state)?;
        let s = State::new(&cur).with("north", word(facing == Direction::North));
        let s = State::new(&s).with("south", word(facing == Direction::South));
        let s = State::new(&s).with("east", word(facing == Direction::East));
        let s = State::new(&s).with("west", word(facing == Direction::West));
        let s = State::new(&s).with("waterlogged", word(api::placed_in_water(level, pos)));
        level.block_state_id(&s).map(Some)
    }

    fn use_item_on(&self, host: &mut dyn ServerHost, e: &mut mod_api::UseItemOnEvent<'_>) -> Option<InteractionResult> {
        let cur = host.block_state_string(e.state)?;
        let st = State::new(&cur);
        let held = e.click.stack?.item().id(&*host);
        if held != st.id() {
            return None;
        }
        let lx = e.click.hit.point[0] - e.click.pos[0] as f64;
        let lz = e.click.hit.point[2] - e.click.pos[2] as f64;
        let mut sides = [
            ("north", lz),
            ("south", 1.0 - lz),
            ("west", lx),
            ("east", 1.0 - lx),
        ];
        sides.sort_by(|a, b| a.1.total_cmp(&b.1));
        let prop = sides.into_iter().find(|(name, _)| !st.is(name))?.0;
        let level = api::level_of(host, host.dimension())?;
        let b = host.block_state_id(&st.with(prop, "true"))?;
        let _ = level.set_block(host, e.click.pos, b, BlockUpdateFlags::CLIENTS | BlockUpdateFlags::NEIGHBORS);
        shrink_hand(host, &e.click);
        let at = [e.click.pos[0] as f64 + 0.5, e.click.pos[1] as f64 + 0.5, e.click.pos[2] as f64 + 0.5];
        api::play_sound(host, level, "minecraft:block.netherite_block.place", at, SoundSource::Blocks, 1.0, 0.8);
        Some(InteractionResult::Success)
    }
}

/// `SupportBlock`: faces clicked face; click with shaft/fluid_pipe to encase.
struct Support {
    metal: &'static str,
}

#[mod_api::horizon_part]
impl BlockPart for Support {
    fn state_for_placement(&self, level: &dyn mod_api::LevelHost, e: &mut mod_api::StateForPlacementEvent<'_>) -> Option<Option<BlockState>> {
        let pos = [e.context.pos.x, e.context.pos.y, e.context.pos.z];
        let cur = level.state_string(e.state)?;
        let s = State::new(&cur).with("facing", dir_name(e.context.face));
        let s = State::new(&s).with("waterlogged", word(api::placed_in_water(level, pos)));
        level.block_state_id(&s).map(Some)
    }

    fn use_item_on(&self, host: &mut dyn ServerHost, e: &mut mod_api::UseItemOnEvent<'_>) -> Option<InteractionResult> {
        let held = e.click.stack?.item().id(&*host);
        let cur = host.block_state_string(e.state)?;
        let st = State::new(&cur);
        let level = api::level_of(host, host.dimension())?;
        let facing = st.get("facing").unwrap_or("up");
        let wl = word(st.is("waterlogged"));
        if held == "create:shaft" {
            let target = format!("createdeco:{}_support_encased_shaft[facing={facing},waterlogged={wl}]", self.metal);
            let b = host.block_state_id(&target)?;
            let _ = level.set_block(host, e.click.pos, b, BlockUpdateFlags::CLIENTS | BlockUpdateFlags::NEIGHBORS);
            shrink_hand(host, &e.click);
            let at = [e.click.pos[0] as f64 + 0.5, e.click.pos[1] as f64 + 0.5, e.click.pos[2] as f64 + 0.5];
            api::play_sound(host, level, "minecraft:block.netherite_block.hit", at, SoundSource::Blocks, 0.5, 1.25);
            return Some(InteractionResult::Success);
        }
        if held == "create:fluid_pipe" {
            let target = format!("createdeco:{}_support_encased_pipe[facing={facing},waterlogged={wl},window=false]", self.metal);
            let b = host.block_state_id(&target)?;
            let _ = level.set_block(host, e.click.pos, b, BlockUpdateFlags::CLIENTS | BlockUpdateFlags::NEIGHBORS);
            shrink_hand(host, &e.click);
            let at = [e.click.pos[0] as f64 + 0.5, e.click.pos[1] as f64 + 0.5, e.click.pos[2] as f64 + 0.5];
            api::play_sound(host, level, "minecraft:block.netherite_block.hit", at, SoundSource::Blocks, 0.5, 1.25);
            return Some(InteractionResult::Success);
        }
        None
    }
}

/// `SupportWedgeBlock`: facing + orientation from clicked face and pitch.
struct SupportWedge;

#[mod_api::horizon_part]
impl BlockPart for SupportWedge {
    fn state_for_placement(&self, level: &dyn mod_api::LevelHost, e: &mut mod_api::StateForPlacementEvent<'_>) -> Option<Option<BlockState>> {
        let c = &e.context;
        let pos = [c.pos.x, c.pos.y, c.pos.z];
        let facing = opposite(horiz_from_yaw(c.yaw));
        let loc = match c.face {
            Direction::Up => 3,
            Direction::Down => 1,
            _ => if c.pitch > 0.0 { 3 } else { 1 },
        };
        let cur = level.state_string(e.state)?;
        let s = State::new(&cur).with("facing", dir_name(facing));
        let s = State::new(&s).with("orientation", &loc.to_string());
        let s = State::new(&s).with("waterlogged", word(api::placed_in_water(level, pos)));
        level.block_state_id(&s).map(Some)
    }
}

/// `FaceAttachedHorizontalDirectionalBlock`: Decals & Dyed Placards.
struct FaceAttached;

#[mod_api::horizon_part]
impl BlockPart for FaceAttached {
    fn state_for_placement(&self, level: &dyn mod_api::LevelHost, e: &mut mod_api::StateForPlacementEvent<'_>) -> Option<Option<BlockState>> {
        let c = &e.context;
        let (face, facing) = match c.face {
            Direction::Up => ("floor", horiz_from_yaw(c.yaw)),
            Direction::Down => ("ceiling", horiz_from_yaw(c.yaw)),
            d => ("wall", d),
        };
        let cur = level.state_string(e.state)?;
        let s = State::new(&cur).with("face", face);
        let s = State::new(&s).with("facing", dir_name(facing));
        level.block_state_id(&s).map(Some)
    }
}

/// `ShippingContainerBlock`: places along horizontal axis of look direction.
struct ShippingContainer;

#[mod_api::horizon_part]
impl BlockPart for ShippingContainer {
    fn state_for_placement(&self, level: &dyn mod_api::LevelHost, e: &mut mod_api::StateForPlacementEvent<'_>) -> Option<Option<BlockState>> {
        let d = horiz_from_yaw(e.context.yaw);
        let axis = match d {
            Direction::East | Direction::West => "x",
            _ => "z",
        };
        let cur = level.state_string(e.state)?;
        let s = State::new(&cur).with("axis", axis);
        level.block_state_id(&s).map(Some)
    }
}

/// `CoinStackBlock`: requires non-empty support below.
struct CoinStackBlock;

#[mod_api::horizon_part]
impl BlockPart for CoinStackBlock {
    fn can_survive(&self, level: &dyn mod_api::LevelHost, e: &mut mod_api::CanSurviveEvent) -> Option<bool> {
        let below = level.block_state([e.pos.x, e.pos.y - 1, e.pos.z]).and_then(|b| level.state_string(b)).unwrap_or_default();
        Some(!api::replaceable(State::new(&below).id()))
    }

    fn update_shape(&self, level: &mut dyn mod_api::LevelTicksHost, e: &mut mod_api::UpdateShapeEvent) -> Option<BlockState> {
        let below = level.block_state([e.pos.x, e.pos.y - 1, e.pos.z]).and_then(|b| level.state_string(b)).unwrap_or_default();
        if api::replaceable(State::new(&below).id()) {
            level.block_state_id("minecraft:air")
        } else {
            None
        }
    }
}

/// `CoinStackItem`: places a 1-layer coin stack block or adds a layer (up to 8) to a matching coin stack block.
struct CoinStackItem {
    block_id: &'static str,
}

#[mod_api::horizon_part]
impl ItemPart for CoinStackItem {
    fn use_on(&self, side: HostSide, e: &mut mod_api::UseOnEvent<'_>) -> Option<InteractionResult> {
        let HostSide::Server(host) = side else {
            return Some(InteractionResult::Success);
        };
        let player = host.player(e.player)?;
        let level = player.entity().level(&*host)?;
        let clicked_pos = e.pos;
        let clicked_str = level.block_state(&*host, clicked_pos).and_then(|b| host.block_state_string(b)).unwrap_or_default();
        let clicked = State::new(&clicked_str);

        let shrink = |host: &mut dyn ServerHost| {
            if !player.is_creative(&*host).unwrap_or(false) {
                let living = LivingRef::new(player.entity());
                if let Some(stack) = living.hand_item(&*host, e.hand) {
                    let _ = living.set_hand_item(host, e.hand, stack.shrink(1));
                }
            }
        };

        if clicked.id() == self.block_id {
            let layers = clicked.number("layers").unwrap_or(1);
            if layers < 8 {
                let next_layers = layers + 1;
                let wl = if next_layers == 8 { "false" } else { word(clicked.is("waterlogged")) };
                let s = clicked.with("layers", &next_layers.to_string());
                let s = State::new(&s).with("waterlogged", wl);
                let b = host.block_state_id(&s)?;
                let _ = level.set_block(host, clicked_pos, b, BlockUpdateFlags::CLIENTS | BlockUpdateFlags::NEIGHBORS);
                shrink(host);
                let at = [clicked_pos[0] as f64 + 0.5, clicked_pos[1] as f64 + 0.5, clicked_pos[2] as f64 + 0.5];
                api::play_sound(host, level, "minecraft:block.chain.place", at, SoundSource::Blocks, 1.0, 1.0);
                return Some(InteractionResult::Success);
            }
        }

        let target_pos = if api::replaceable(clicked.id()) {
            clicked_pos
        } else {
            add(clicked_pos, e.face)
        };
        let target_str = level.block_state(&*host, target_pos).and_then(|b| host.block_state_string(b)).unwrap_or_default();
        if !api::replaceable(State::new(&target_str).id()) {
            return None;
        }
        let below_str = level.block_state(&*host, [target_pos[0], target_pos[1] - 1, target_pos[2]]).and_then(|b| host.block_state_string(b)).unwrap_or_default();
        if api::replaceable(State::new(&below_str).id()) {
            return None;
        }
        let wl = word(State::new(&target_str).id() == "minecraft:water");
        let b = host.block_state_id(&format!("{}[layers=1,waterlogged={wl}]", self.block_id))?;
        let _ = level.set_block(host, target_pos, b, BlockUpdateFlags::CLIENTS | BlockUpdateFlags::NEIGHBORS);
        shrink(host);
        let at = [target_pos[0] as f64 + 0.5, target_pos[1] as f64 + 0.5, target_pos[2] as f64 + 0.5];
        api::play_sound(host, level, "minecraft:block.chain.place", at, SoundSource::Blocks, 1.0, 1.0);
        Some(InteractionResult::Success)
    }
}

//! Create Deco by talrey (CC0), commit 0863b77. Standalone Horizon native mod using `physblock::api`.

use mod_api::{
    self, BlockPart, BlockState, BlockUpdateFlags, Direction, Hooks, InteractionResult, RandomSource,
    Registrar, RegistrationContext, ServerHost, SoundSource, SupportType,
};
use physblock::api::{self, State};

const METALS: [&str; 6] = ["andesite", "zinc", "copper", "brass", "iron", "industrial_iron"];

#[derive(Default)]
struct CreateDeco;

#[mod_api::horizon_mod]
impl Hooks for CreateDeco {
    fn register(&self, r: &mut dyn Registrar, _cx: &RegistrationContext) {
        for metal in ["andesite", "zinc", "brass", "industrial_iron"] {
            for kind in ["door", "trapdoor"] {
                let key = r.block_key(&format!("createdeco:{metal}_{kind}"));
                r.block_part(key, Opens);
            }
        }
        for metal in METALS {
            api::register_pillar(r, &format!("createdeco:{metal}_sheet_metal"));
            let key = r.block_key(&format!("createdeco:{metal}_hull"));
            r.block_part(key, Hull);
            api::wrench::on_use(&format!("createdeco:{metal}_mesh_fence"), |host, u| {
                let up = u.state.get("up") != Some("true");
                let Some(b) = host.block_state_id(&u.state.with("up", word(up))) else { return false };
                let _ = u.level.set_block(host, u.pos, b, BlockUpdateFlags::CLIENTS | BlockUpdateFlags::NEIGHBORS);
                let at = [u.pos[0] as f64 + 0.5, u.pos[1] as f64 + 0.5, u.pos[2] as f64 + 0.5];
                let pitch = 0.5 + (api::rand() as f32) * 0.5;
                api::play_sound(host, u.level, "create:wrench_rotate", at, SoundSource::Blocks, 1.0, pitch);
                true
            });
            for color in ["yellow", "red", "green", "blue"] {
                let id: &'static str = format!("createdeco:{color}_{metal}_lamp").leak();
                let key = r.block_key(id);
                r.block_part(key, Lamp);
                api::wrench::allow(id);
            }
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

fn sub(a: [i32; 3], b: [i32; 3]) -> [i32; 3] {
    [a[0] - b[0], a[1] - b[1], a[2] - b[2]]
}

fn word(on: bool) -> &'static str {
    if on { "true" } else { "false" }
}

fn points(s: &str) -> Direction {
    State::new(s).facing().unwrap_or(Direction::Up)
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

/// `CageLampBlock`: lit by the block it hangs on, the other way round after a click.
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

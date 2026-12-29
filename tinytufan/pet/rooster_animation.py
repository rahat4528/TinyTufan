"""Natural animation & non-repeating behavior state machine for the Bangladeshi Deshi rooster."""

from __future__ import annotations

import math
import random
from dataclasses import dataclass

from tinytufan.pet.moods import Mood
from tinytufan.pet.states import PetState

ROOSTER_ACTIONS: tuple[str, ...] = ("idle", "walk", "forage", "crow", "react")


@dataclass(frozen=True)
class RoosterFrame:
    """Pose values consumed by RoosterPainter for a single rendered frame."""

    action: str = "idle"
    mood: Mood = Mood.CONTENT
    state: PetState = PetState.PERCHED
    head_turn: float = 0.0        # -1.0 (left) .. +1.0 (right) quick head turns
    head_bob_y: float = 0.0       # Vertical bob (1 per walk step, down on peck)
    neck_stretch: float = 0.0     # 0..1 upright stretch during crowing
    chest_puff: float = 0.0       # 0..1 proud chest puff during crowing
    beak_open: float = 0.0        # 0..1 beak gap (synced to real audio envelope when playing)
    blink: float = 0.0            # 0..1 eyelid close
    feather_ruffle: float = 0.0   # 0..1 soft idle ruffle vibration
    wing_flap: float = 0.0        # 0..1 wing raise/flap during crow/alert
    leg_left_lift: float = 0.0    # 0..1 left foot lift/scratch
    leg_right_lift: float = 0.0   # 0..1 right foot lift/scratch
    leg_left_swing: float = 0.0   # -1..+1 horizontal stride/scratch
    leg_right_swing: float = 0.0  # -1..+1 horizontal stride/scratch
    body_pitch: float = 0.0       # degrees (+ tilts forward for forage/peck, - leans tall for crow)
    body_offset_x: float = 0.0    # subtle step-back/step-away shift (logical px)
    body_offset_y: float = 0.0    # subtle height shift (logical px)
    tail_sway: float = 0.0        # degrees gentle sickle-tail sway
    facing: int = 1               # +1 right, -1 left
    breath: float = 0.0           # subtle chest breathing
    rotation_deg: float = 0.0     # Whole-body rotation (tumble, climb tilt, dizzy wobble)
    squash_x: float = 1.0         # Horizontal landing squash
    squash_y: float = 1.0         # Vertical landing stretch
    held_amount: float = 0.0      # 0..1 held/dragged blend
    dizzy_amount: float = 0.0     # 0..1 dizzy stars/wobble blend
    dizzy_phase: float = 0.0      # Spinning phase for dizzy stars
    fall_amount: float = 0.0      # 0..1 airborne falling/tumbling blend
    mood_phase: float = 0.0       # Continuous phase for mood accents (Zzz, sparkle, etc.)
    feed_amount: float = 0.0      # 0..1 cheerful grain eating blend
    pet_amount: float = 0.0       # 0..1 gentle petting hearts blend


def _damp(current: float, target: float, rate: float, dt: float) -> float:
    return current + (target - current) * (1.0 - math.exp(-rate * dt))


class RoosterAnimator:
    """Drives natural, non-repetitive Deshi rooster movements across moods and physics states."""

    MIN_CROW_GAP_S = 20.0

    def __init__(
        self,
        rng: random.Random | None = None,
        state: PetState = PetState.PERCHED,
        mood: Mood = Mood.CONTENT,
        reduced_motion: bool = False,
    ) -> None:
        self._rng = rng or random.Random()
        self.state = state
        self.mood = mood
        self.reduced_motion = bool(reduced_motion)

        self._elapsed = 0.0
        self._action = "idle"
        self._action_timer = 0.0
        self._action_duration = 3.2
        self._last_action = "idle"
        self._last_crow_at = -self.MIN_CROW_GAP_S
        self._crow_flap_this_time = False
        self._crow_beak_override: float | None = None
        self._facing = 1

        self._head_turn_target = 0.0
        self._head_turn = 0.0
        self._next_head_turn = 1.1
        self._blink_timer = 0.0
        self._next_blink = 2.6
        self._ruffle_timer = 0.0
        self._next_ruffle = 5.5

        # Smooth blended channels
        self._neck_stretch = 0.0
        self._chest_puff = 0.0
        self._body_pitch = 0.0
        self._beak_open = 0.0
        self._wing_flap = 0.0
        self._rotation_deg = 0.0
        self._held_amount = 0.0
        self._fall_amount = 0.0
        self._dizzy_amount = 0.0
        self._feed_timer = 0.0
        self._pet_timer = 0.0
        self._squash_x = 1.0
        self._squash_y = 1.0

    @property
    def elapsed(self) -> float:
        return self._elapsed

    @property
    def action(self) -> str:
        return self._action

    @property
    def facing(self) -> int:
        return self._facing

    def trigger_feed(self, duration: float = 2.6) -> None:
        """Play a cheerful grain-pecking animation."""
        self._feed_timer = max(0.5, float(duration))
        self.trigger_action("forage", duration=duration)

    def trigger_pet(self, duration: float = 2.4) -> None:
        """Play a happy feathered petting animation with floating hearts."""
        self._pet_timer = max(0.5, float(duration))
        if self._action != "crow":
            self.trigger_action("idle", duration=duration)

    def trigger_squash(self, strength: float) -> None:
        """Apply temporary landing squash/stretch (skipped in reduced motion)."""
        if self.reduced_motion:
            return
        s = max(0.0, min(1.0, float(strength)))
        self._squash_x = max(self._squash_x, 1.0 + 0.16 * s)
        self._squash_y = min(self._squash_y, 1.0 - 0.14 * s)

    def current_frame(self) -> RoosterFrame:
        return self.advance(0.0)

    def can_crow(self) -> bool:
        return (self._elapsed - self._last_crow_at) >= self.MIN_CROW_GAP_S

    def set_crow_beak_envelope(self, openness: float | None) -> None:
        """Supply live audio amplitude (0..1) so beak syncs directly to real crow audio."""
        if openness is None:
            self._crow_beak_override = None
        else:
            self._crow_beak_override = max(0.0, min(1.0, float(openness)))

    def trigger_action(self, action: str, duration: float | None = None) -> None:
        """Force a specific action cleanly (used for reactions, crow button, and previews)."""
        clean = action.strip().lower()
        if clean not in ROOSTER_ACTIONS:
            return
        self._last_action = self._action
        self._action = clean
        self._action_timer = 0.0
        if clean == "crow":
            self._last_crow_at = self._elapsed
            self._crow_flap_this_time = self._rng.random() < 0.65
            self._action_duration = duration if duration is not None else 3.4
        elif clean == "forage":
            self._action_duration = duration if duration is not None else 4.2
        elif clean == "walk":
            self._action_duration = duration if duration is not None else 3.6
            if self._rng.random() < 0.35:
                self._facing *= -1
        elif clean == "react":
            self._action_duration = duration if duration is not None else 2.2
        else:
            self._action_duration = duration if duration is not None else self._rng.uniform(2.6, 5.2)

    def react_to_proximity(self, cursor_left_of_rooster: bool) -> bool:
        """Look, step away, and hurry off briefly when the pointer comes too close."""
        if self._action == "crow":
            return False
        self._facing = 1 if cursor_left_of_rooster else -1
        self.trigger_action("react", duration=2.2)
        return True

    def _pick_next_action(self) -> None:
        """Choose the next natural action without falling into an obvious repeating loop."""
        if self.state in (PetState.DRAGGED, PetState.FALLING, PetState.TUMBLING, PetState.DIZZY):
            self.trigger_action("idle")
            return
        weights: dict[str, float] = {
            "idle": 3.4,
            "walk": 2.4,
            "forage": 2.6,
            "crow": 1.1 if self.can_crow() else 0.0,
        }
        # Discourage repeating the exact same action back-to-back
        if self._last_action in weights:
            weights[self._last_action] *= 0.25
        if self._action in weights:
            weights[self._action] *= 0.3

        choices = list(weights.keys())
        probs = [weights[c] for c in choices]
        total = sum(probs)
        if total <= 0.0:
            self.trigger_action("idle")
            return
        r = self._rng.uniform(0.0, total)
        acc = 0.0
        chosen = "idle"
        for c, w in zip(choices, probs):
            acc += w
            if r <= acc:
                chosen = c
                break
        self.trigger_action(chosen)

    def advance(self, dt: float, rotation_deg: float = 0.0) -> RoosterFrame:
        dt = max(0.0, min(0.1, float(dt)))
        self._elapsed += dt
        self._action_timer += dt

        if self._feed_timer > 0.0:
            self._feed_timer = max(0.0, self._feed_timer - dt)
        if self._pet_timer > 0.0:
            self._pet_timer = max(0.0, self._pet_timer - dt)

        if self._action_timer >= self._action_duration:
            self._pick_next_action()

        t = self._elapsed
        at = self._action_timer
        dur = max(0.1, self._action_duration)
        prog = min(1.0, at / dur)
        calm = 0.28 if self.reduced_motion else 1.0

        # Smooth physics state blends
        self._held_amount = _damp(self._held_amount, 1.0 if self.state == PetState.DRAGGED else 0.0, 14.0, dt)
        airborne = self.state in (PetState.FALLING, PetState.TUMBLING)
        self._fall_amount = _damp(self._fall_amount, 1.0 if airborne else 0.0, 12.0, dt)
        dizzy_on = self.state == PetState.DIZZY or self.mood == Mood.DIZZY
        self._dizzy_amount = _damp(self._dizzy_amount, 1.0 if dizzy_on else 0.0, 8.0, dt)
        self._squash_x = _damp(self._squash_x, 1.0, 14.0, dt)
        self._squash_y = _damp(self._squash_y, 1.0, 14.0, dt)
        target_rot = rotation_deg
        if self._dizzy_amount > 0.05 and abs(rotation_deg) < 0.01:
            target_rot = math.sin(t * 7.5) * 6.0 * self._dizzy_amount * calm
        self._rotation_deg = _damp(self._rotation_deg, target_rot, 16.0, dt)

        # Blinking
        blink = 0.0
        if self._blink_timer > 0.0:
            self._blink_timer -= dt
            bp = 1.0 - max(0.0, self._blink_timer) / 0.14
            blink = math.sin(bp * math.pi)
        else:
            self._next_blink -= dt
            if self._next_blink <= 0.0:
                self._blink_timer = 0.14
                self._next_blink = self._rng.uniform(2.0, 5.2)

        # Idle quick head turns & feather ruffles
        self._next_head_turn -= dt
        if self._next_head_turn <= 0.0:
            self._head_turn_target = self._rng.choice((-0.85, -0.4, 0.0, 0.45, 0.9))
            self._next_head_turn = self._rng.uniform(0.65, 2.1)
        alpha_ht = min(1.0, dt * 11.0)
        self._head_turn += (self._head_turn_target - self._head_turn) * alpha_ht

        ruffle = 0.0
        if self._action == "idle" and not self.reduced_motion:
            if self._ruffle_timer > 0.0:
                self._ruffle_timer -= dt
                ruffle = math.sin((1.0 - max(0.0, self._ruffle_timer) / 0.45) * math.pi) * (
                    0.5 + 0.5 * math.sin(t * 48.0)
                )
            else:
                self._next_ruffle -= dt
                if self._next_ruffle <= 0.0:
                    self._ruffle_timer = 0.45
                    self._next_ruffle = self._rng.uniform(5.0, 10.5)

        # Target pose by action
        target_neck = 0.0
        target_chest = 0.0
        target_pitch = 0.0
        target_beak = 0.0
        target_flap = 0.0
        head_bob = 0.0
        leg_l_lift = leg_r_lift = 0.0
        leg_l_swing = leg_r_swing = 0.0
        offset_x = offset_y = 0.0

        if self._action == "walk":
            step_phase = at * 7.2
            s = math.sin(step_phase)
            c = math.cos(step_phase)
            leg_l_swing = s * calm
            leg_r_swing = -s * calm
            leg_l_lift = max(0.0, c) * calm
            leg_r_lift = max(0.0, -c) * calm
            # One head bob per step (2 bobs per full stride cycle)
            head_bob = abs(math.sin(step_phase)) * 6.5 * calm
            target_pitch = 4.0 * calm
            offset_y = -abs(math.cos(step_phase)) * 2.5 * calm

        elif self._action == "forage":
            # 0.0-0.45: 2-3 ground scratches; 0.45-0.6: step back; 0.6-1.0: quick pecks
            if prog < 0.45:
                sc_p = (prog / 0.45) * 2.5
                kick = max(0.0, math.sin(sc_p * math.pi * 2.0))
                leg_r_swing = -kick * 0.9 * calm
                leg_r_lift = kick * 0.55 * calm
                target_pitch = 16.0 * calm
                offset_y = 2.0 * calm
            elif prog < 0.60:
                back = (prog - 0.45) / 0.15
                offset_x = -math.sin(back * math.pi) * 8.0 * calm
                target_pitch = 8.0 * calm
            else:
                pk_p = ((prog - 0.60) / 0.40) * 3.0
                peck = max(0.0, math.sin(pk_p * math.pi))
                target_pitch = (22.0 + peck * 34.0) * calm
                head_bob = peck * 18.0 * calm
                target_beak = peck * 0.45

        elif self._action == "crow":
            # Stand tall, optional wing flap, puff chest, stretch neck, hold open beak for call, relax
            if prog < 0.22:
                ramp = prog / 0.22
                target_neck = ramp * 0.75
                target_chest = ramp * 0.8
                target_pitch = -ramp * 14.0
                if self._crow_flap_this_time and not self.reduced_motion:
                    target_flap = abs(math.sin(prog / 0.22 * math.pi * 3.0))
            elif prog < 0.78:
                target_neck = 1.0
                target_chest = 1.0
                target_pitch = -20.0
                call_p = (prog - 0.22) / 0.56
                # Natural 4-syllable "cock-a-doodle-doo" contour when no live audio envelope overrides
                if self._crow_beak_override is not None:
                    target_beak = self._crow_beak_override
                else:
                    if call_p < 0.18:
                        target_beak = 0.75
                    elif call_p < 0.30:
                        target_beak = 0.32
                    elif call_p < 0.48:
                        target_beak = 0.90
                    elif call_p < 0.58:
                        target_beak = 0.40
                    else:
                        target_beak = 1.0 * max(0.0, 1.0 - max(0.0, (call_p - 0.82) / 0.18))
                offset_y = -4.0 * calm
            else:
                relax = (prog - 0.78) / 0.22
                keep = 1.0 - relax
                target_neck = keep
                target_chest = keep
                target_pitch = -20.0 * keep
                target_beak = 0.0

        elif self._action == "react":
            # Look, step away slightly, quick wing lift, then hurry off
            if prog < 0.35:
                target_neck = 0.55
                target_pitch = -8.0
                target_flap = 0.4 * calm
            else:
                hp = (prog - 0.35) / 0.65
                step_phase = hp * 10.0
                leg_l_swing = math.sin(step_phase) * calm
                leg_r_swing = -math.sin(step_phase) * calm
                leg_l_lift = max(0.0, math.cos(step_phase)) * calm
                leg_r_lift = max(0.0, -math.cos(step_phase)) * calm
                head_bob = abs(math.sin(step_phase)) * 5.0 * calm
                offset_x = math.sin(hp * math.pi) * 14.0 * calm * self._facing
                target_flap = 0.65 * abs(math.sin(step_phase * 0.5)) * calm
                target_pitch = 8.0 * calm

        # Physics-state & mood adjustments
        if self.state == PetState.DRAGGED:
            # Held dangle & balance flutter
            leg_l_swing = math.sin(t * 6.2) * 0.42 * calm
            leg_r_swing = -math.sin(t * 6.2) * 0.42 * calm
            leg_l_lift = 0.35
            leg_r_lift = 0.35
            target_flap = max(target_flap, (0.28 + 0.18 * math.sin(t * 14.0)) * calm)
        elif airborne:
            leg_l_swing = math.sin(t * 9.5) * 0.55 * calm
            leg_r_swing = -math.sin(t * 9.5) * 0.55 * calm
            leg_l_lift = 0.45
            leg_r_lift = 0.45
            target_flap = max(target_flap, (0.45 + 0.3 * abs(math.sin(t * 18.0))) * calm)
        elif self.state == PetState.PERCHED and self._action == "idle" and self._feed_timer <= 0.0:
            # Swings legs playfully while perched
            leg_l_swing = math.sin(t * 3.1) * 0.46 * calm
            leg_r_swing = -math.sin(t * 3.1) * 0.46 * calm
            leg_l_lift = 0.14
            leg_r_lift = 0.14

        if self.mood == Mood.SLEEPY:
            target_pitch += 7.0
            blink = max(blink, 0.58)
        elif self.mood == Mood.UPSET:
            self._head_turn = -0.35
            target_pitch -= 4.0
        elif self.mood == Mood.EXCITED or self._pet_timer > 0.0:
            target_chest = max(target_chest, 0.25)

        if self._feed_timer > 0.0:
            # Energetic grain pecking
            pk = max(0.0, math.sin(t * 10.5))
            target_pitch = max(target_pitch, (20.0 + pk * 32.0) * calm)
            head_bob = max(head_bob, pk * 16.0 * calm)
            target_beak = max(target_beak, pk * 0.45)

        # Smooth exponential damping so transitions never snap
        blend = min(1.0, dt * 10.0)
        self._neck_stretch += (target_neck - self._neck_stretch) * blend
        self._chest_puff += (target_chest - self._chest_puff) * blend
        self._body_pitch += (target_pitch - self._body_pitch) * blend
        self._beak_open += (target_beak - self._beak_open) * min(1.0, dt * 18.0)
        self._wing_flap += (target_flap - self._wing_flap) * min(1.0, dt * 16.0)

        breath_amp = 0.9 if self.mood == Mood.SLEEPY else 1.4
        breath = math.sin(t * (1.5 if self.mood == Mood.SLEEPY else 2.1)) * breath_amp * calm
        tail_amp = 15.0 if self.state == PetState.PERCHED else (5.0 if self._action != "crow" else 2.0)
        tail_sway = math.sin(t * (2.6 if self._action in ("walk", "idle") else 1.5)) * tail_amp * calm

        return RoosterFrame(
            action=self._action,
            mood=self.mood,
            state=self.state,
            head_turn=self._head_turn * calm,
            head_bob_y=head_bob,
            neck_stretch=self._neck_stretch,
            chest_puff=self._chest_puff,
            beak_open=self._beak_open,
            blink=blink,
            feather_ruffle=ruffle,
            wing_flap=self._wing_flap,
            leg_left_lift=leg_l_lift,
            leg_right_lift=leg_r_lift,
            leg_left_swing=leg_l_swing,
            leg_right_swing=leg_r_swing,
            body_pitch=self._body_pitch,
            body_offset_x=offset_x,
            body_offset_y=offset_y,
            tail_sway=tail_sway,
            facing=self._facing,
            breath=breath,
            rotation_deg=self._rotation_deg,
            squash_x=self._squash_x,
            squash_y=self._squash_y,
            held_amount=self._held_amount,
            dizzy_amount=self._dizzy_amount,
            dizzy_phase=t * 4.5,
            fall_amount=self._fall_amount,
            mood_phase=t * 2.2,
            feed_amount=min(1.0, self._feed_timer / 0.8) if self._feed_timer > 0.0 else 0.0,
            pet_amount=min(1.0, self._pet_timer / 0.8) if self._pet_timer > 0.0 else 0.0,
        )

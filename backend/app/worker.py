"""Durable queue consumer. Run separately: python -m app.worker."""

import argparse
import asyncio
import io
import json
import logging
from collections.abc import AsyncIterator, Callable, Sequence
from contextlib import asynccontextmanager
from dataclasses import replace
from typing import TypeVar
from uuid import uuid4

import httpx
from PIL import Image
from pydantic import TypeAdapter, ValidationError

from .config import Settings
from .depth import LAYERS, split_panel
from .fraction_context import CONTEXTS, CONTEXTUAL_ENDING, ContextSelection, context_prompt
from .gemini import gemini_providers
from .library_episode import (
    LibraryProblem,
    LibraryStory,
    LibraryText,
    episode_payload,
    library_prompt,
    validate_library_story,
)
from .moderation import moderate_student_text
from .my_story import (
    MyStory,
    custom_cast_prompt,
    my_story_image_prompt,
    my_story_prompt,
    prepared_portrait,
    speaker_name,
    validate_my_story,
)
from .prepared_art import ART_DIR, PREPARED_PANELS, PREPARED_SPEAKERS, live_cast_reference
from .problems import EquationProblem, Problem, boss_rounds, problem_from_dict
from .providers import (
    ImageProvider,
    OpenAIHTTP,
    OpenAIImageProvider,
    OpenAITextProvider,
    ProviderError,
    TextProvider,
    normalize_png,
)
from .schemas import (
    Boss,
    BossRound,
    Comic,
    ContinuationRequest,
    Exercise,
    JobRequest,
    Panel,
    PanelLayers,
    PanelPlaceholder,
    StoryOptions,
)
from .side_episode import SideProblem, side_payload, side_prompt
from .storage import Store
from .story import (
    TOPIC_ENDING,
    PreparedStory,
    ScenePanel,
    Story,
    StoryRuleError,
    boss_story_prompt,
    boss_story_schema,
    image_prompt,
    text_prompt,
    validate_story,
)
from .story_cache import CachedStory, StoryCache, story_cache_from_settings

logger = logging.getLogger(__name__)
LANGS = ("ru", "kk")
QUEUED_REQUEST = TypeAdapter(JobRequest | ContinuationRequest)
# Worth another storyboard attempt: the model broke a rule, or the call did not complete.
RETRYABLE_STORY_ERRORS = {"invalid_provider_output", "provider_timeout", "provider_unavailable"}
BOSS_KIND = {"fractions": "fraction-slime", "equations": "x-master"}


# What a rejected rule means, in words a model can act on (the rule name alone is too terse).
RULE_HELP = {
    "no_number_words": "Outside the exercise and hints, write no number in words or digits, "
    "including how many heroes or friends there are (трое, пять друзей, бес дос, үшеуміз), how "
    "much of anything there is (одна бутылка, бір бөтелке) and order words (первый, бірінші, "
    "екіншісі). Say «все вместе», «друзья», «бәріміз» instead, and do not quote the hints.",
    "exact_exercise_panel_text": "Copy the exercise text into the fourth panel exactly as given, "
    "character for character, with nothing added or removed.",
    "cyrillic_narrative": "Write every narrative field, including names, in Cyrillic only, "
    "with no Latin letters: no variable x, no quoting the exercise or the hints in dialogue.",
}


def with_feedback(prompt: str, rejected: str | None) -> str:
    """Tell the model which rule its previous storyboard broke (rule names only)."""
    if rejected is None:
        return prompt
    try:
        data = json.loads(prompt)
    except ValueError:
        return prompt
    if not isinstance(data, dict):
        return prompt
    data["previous_attempt_rejected"] = {
        "reason": rejected,
        "instruction": "Your previous answer was rejected for this reason. Write a new answer "
        "that follows every rule in task exactly.",
    }
    rule = rejected.rsplit(":", 1)[-1]
    if rule in RULE_HELP:
        data["previous_attempt_rejected"]["how_to_fix"] = RULE_HELP[rule]
    return json.dumps(data, ensure_ascii=False)


StoryType = TypeVar("StoryType")


class Worker:
    def __init__(
        self,
        store: Store,
        text: TextProvider,
        image: ImageProvider | None,
        settings: Settings,
        cache: StoryCache | None = None,
        moderator: TextProvider | None = None,
    ):
        self.store = store
        self.text = text
        self.moderator = moderator  # the gateway's safety model, if configured
        self.image = image
        self.settings = settings
        self.cache = cache

    async def run_once(self) -> bool:
        claim = self.store.claim(self.settings.job_timeout + 30)
        if claim is None:
            return False
        comic_id = claim["artwork_id"] or str(uuid4())
        directory = self.store.images_dir / comic_id
        published = False
        keep_saved_panels = False
        try:
            await asyncio.wait_for(
                self.generate(claim, comic_id), timeout=self.settings.job_timeout
            )
            published = True
        except asyncio.CancelledError:
            self.store.fail(claim, "worker_interrupted")
            raise
        except asyncio.TimeoutError:
            self.store.fail(claim, "job_timeout")
        except ProviderError as exc:
            keep_saved_panels = exc.code == "image_generation_failed"
            self.store.fail(claim, exc.code)
            if exc.stage:
                logger.info("Job %s provider stage: %s", claim["id"], exc.stage)
        except Exception:
            # Do not log model output, API keys, upstream bodies, or private answers.
            self.store.fail(claim, "generation_failed")
        finally:
            if not published and directory.exists():
                # Only remove this attempt's known files; never recursively delete a data root.
                for index in range(1, 7):
                    if not keep_saved_panels:
                        (directory / f"{index}.png").unlink(missing_ok=True)
                        for layer in LAYERS:
                            (directory / f"{index}-{layer}.webp").unlink(missing_ok=True)
                    (directory / f"{index}.{claim['owner']}.tmp").unlink(missing_ok=True)
                if not keep_saved_panels:
                    (directory / "_cast.png").unlink(missing_ok=True)
                (directory / f"_cast.{claim['owner']}.tmp").unlink(missing_ok=True)
                if not any(directory.iterdir()):
                    directory.rmdir()
        status = self.store.job(claim["id"])
        logger.info("Job %s: %s (%s)", claim["id"], status.status, status.errorCode)
        return True

    async def moderate(self, student_data: dict):
        """Screen a child's text in Kazakhstan (the gateway) when possible, else the main provider.

        A rejection stands; only an unreachable or broken gateway falls back.
        """
        if self.moderator is not None:
            try:
                await moderate_student_text(self.moderator, student_data)
                return
            except ProviderError as exc:
                if exc.code == "student_text_rejected":
                    raise
                logger.warning("Gateway moderation failed (%s); using the main provider", exc.code)
        await moderate_student_text(self.text, student_data)

    async def generate(self, claim: dict, comic_id: str):
        request = QUEUED_REQUEST.validate_json(claim["request"])
        inputs = json.loads(claim["problem"])
        if isinstance(request, ContinuationRequest):
            if request.premise:
                await self.moderate({"premise": request.premise})
            if request.choiceId == "library-cabinet-key":
                library_problem = LibraryProblem(**inputs)
                prompt = library_prompt(request, library_problem)
            else:
                side_problem = SideProblem(**inputs)
                prompt = side_prompt(request, side_problem)
            story = await self.generate_story(
                prompt,
                LibraryStory.model_json_schema(),
                validate_library_story,
            )
            if request.choiceId == "library-cabinet-key":
                payload, hints = episode_payload(comic_id, story, library_problem)
                expected = library_problem.expected
            else:
                payload, hints = side_payload(comic_id, request, story, side_problem)
                expected = side_problem.answer(request.choiceId)
            self.store.begin_panels(claim, len(payload["ru"]["panels"]))
            self.store.publish(
                claim,
                comic_id,
                payload,
                payload["ru"]["exercise"]["id"],
                str(expected),
                hints,
            )
            return

        await self.generate_fraction_comic(claim, comic_id, request, problem_from_dict(inputs))

    async def generate_fraction_comic(
        self,
        claim: dict,
        comic_id: str,
        request: JobRequest,
        problem: Problem | EquationProblem,
    ):
        """Fractions or equations comic (classic or My Story) with a panel-four boss."""
        clock = asyncio.get_running_loop().time
        # Keep optional effects within the original job deadline, with time left to publish.
        depth_deadline = clock() + self.settings.job_timeout - 2
        checkpoint = claim["storyboard"]
        prepared = self.settings.art_mode == "prepared" and checkpoint is None
        options = request.story  # «Моя история» options, or None for a classic comic
        if options is not None and checkpoint is None:
            student_data = {
                "heroes": [hero.model_dump() for hero in options.customHeroes],
                "setting": options.customSetting,
                "premise": options.premise,
            }
            if any(student_data.values()):
                await self.moderate(student_data)
        if prepared and not all((ART_DIR / file).is_file() for _, file, _ in PREPARED_PANELS):
            raise ProviderError("generation_failed", stage="prepared_art_missing")
        custom_art = bool(options and options.customHeroes and not prepared)
        cache_allowed = checkpoint is None and self.store.draft_author(job_id=claim["id"]) is None
        cached = await self.cached_story(request, problem, prepared) if cache_allowed else None
        if cached is not None:
            story, hit, problem = cached
            # Nothing to write or draw: the story and pictures are reused, the math is new.
            self.store.begin_panels(
                claim,
                len(story.ru.panels),
                problem_inputs=problem.stored_inputs() if isinstance(problem, Problem) else None,
            )
        elif checkpoint is None:
            if isinstance(problem, Problem) and problem.context is None:
                prompt = context_prompt(request)
                available = json.loads(prompt)["available_contexts"]

                def validate_context(raw):
                    selection = ContextSelection.model_validate(raw)
                    if selection.context not in available:
                        raise StoryRuleError("context", "offered_resource")
                    return selection

                schema = ContextSelection.model_json_schema()
                schema["properties"]["context"]["enum"] = list(available)
                selection = await self.generate_story(prompt, schema, validate_context)
                problem = replace(problem, context=selection.context)
            if options is not None:
                story = await self.generate_story(
                    boss_story_prompt(my_story_prompt(request, problem, prepared=prepared)),
                    boss_story_schema(MyStory),
                    lambda raw: validate_my_story(raw, problem, options, require_boss=True),
                )
            else:
                story = await self.generate_story(
                    boss_story_prompt(text_prompt(request, problem, prepared=prepared)),
                    boss_story_schema(PreparedStory if prepared else Story),
                    lambda raw: validate_story(raw, problem, prepared=prepared, require_boss=True),
                )
            self.store.begin_panels(
                claim,
                len(story.ru.panels),
                live_storyboard=None
                if prepared
                else (comic_id, story.model_dump_json(exclude_none=True)),
                problem_inputs=problem.stored_inputs() if isinstance(problem, Problem) else None,
            )
        elif options is not None:
            story = validate_my_story(json.loads(checkpoint), problem, options)
        else:
            story = validate_story(json.loads(checkpoint), problem)
        topic = problem.topic
        context = problem.context if isinstance(problem, Problem) else None
        directory = self.store.images_dir / comic_id
        # Jobs drawn by an older worker have no private cast reference file. Their already
        # saved panels still determine the visual style of the remainder.
        legacy_art = (
            custom_art
            and checkpoint is not None
            and not (directory / "_cast.png").exists()
            and any((directory / f"{i}.png").exists() for i in range(1, 7))
        )
        cast_prompt = (
            custom_cast_prompt(options) if options and custom_art and not legacy_art else None
        )
        speakers_by_scene = {panel.scene: panel.speaker for panel in story.ru.panels}

        def scene_prompt(scene: str) -> str:
            if options is None:
                prompt = image_prompt(scene, topic, context=context, boss=story.boss_design)
            else:
                prompt = my_story_image_prompt(
                    scene,
                    options,
                    topic,
                    custom_reference=not legacy_art,
                    context=context,
                    boss=story.boss_design,
                )
            if self.settings.depth_model is not None:
                hero = {"aldiyar": "Aldiyar", "aruna": "Aruna", "pifik": "Pifik"}.get(
                    speakers_by_scene[scene],
                    "the original hero in the scene",
                )
                prompt += (
                    f" Frame {hero} clearly in the foreground with a readable silhouette. "
                    "Keep the complete scene and the other characters visible."
                )
            return prompt

        if cached is not None:
            aspects = hit.aspects
            image_owner = hit.source_comic_id
        else:
            aspects = (
                {}
                if prepared
                else await self.render_live_images(
                    claim, comic_id, story.ru.panels, scene_prompt, cast_prompt=cast_prompt
                )
            )
            image_owner = comic_id
        if not prepared and cached is None and self.settings.depth_model is not None:
            await self.render_depth(comic_id, tuple(aspects), depth_deadline)

        exercise_id = f"{topic}-{comic_id}"
        answer_format = "whole-number" if topic == "equations" else None
        # Two more server-owned rounds for the boss; the comic's exercise is round one.
        extra = boss_rounds(request, problem)
        rounds = [
            (f"{exercise_id}-r{index}", str(p.expected), {lang: p.hints(lang) for lang in LANGS})
            for index, p in enumerate(extra, 2)
        ]
        payload = {}
        hints = {}
        for lang in ("ru", "kk"):
            localized = getattr(story, lang)
            if options is None:
                panels = [
                    Panel(
                        id=p.id,
                        speaker=PREPARED_SPEAKERS[p.speaker],
                        text=p.text,
                        emotion=p.emotion if p.emotion != "neutral" else None,
                        imageKey=f"{comic_id}-{p.id:02d}",
                        imageAspect=aspects.get(p.id),
                        imageUrl=(
                            f"/api/prepared-art/{p.id}.jpg"
                            if prepared
                            else f"/api/comic-images/{image_owner}/{p.id}.png"
                        ),
                    )
                    for p in localized.panels
                ]
            else:
                panels = my_story_panels(
                    comic_id, localized.panels, options, prepared, aspects, image_owner
                )
            if not prepared:
                for panel in panels:
                    source_dir = self.store.images_dir / image_owner
                    if all((source_dir / f"{panel.id}-{layer}.webp").is_file() for layer in LAYERS):
                        url = f"/api/comic-images/{image_owner}/{panel.id}.png"
                        panel.layers = PanelLayers(
                            backgroundUrl=f"{url}?layer=background",
                            foregroundUrl=f"{url}?layer=foreground",
                        )
            # Close the story with the consequence of solving its problem. The last panel
            # is gated by the reader and the ending never reaches the image provider.
            conclusion = CONTEXTUAL_ENDING[lang] if context else TOPIC_ENDING[topic][lang]
            if conclusion.casefold() not in panels[-1].text.casefold():
                panels[-1].text = f"{panels[-1].text} {conclusion}"
            comic = Comic(
                id=comic_id,
                lang=lang,
                title=localized.title,
                artwork="prepared" if prepared else None,
                panels=panels,
                exercise=Exercise(
                    id=exercise_id, prompt=localized.exercise, answerFormat=answer_format
                ),
                boss=Boss(
                    kind=BOSS_KIND[topic],
                    character=getattr(story.boss_design, lang) if story.boss_design else None,
                    rounds=[
                        BossRound(
                            exerciseId=exercise_id,
                            prompt=localized.exercise,
                            answerFormat=answer_format,
                        ),
                        *(
                            BossRound(
                                exerciseId=round_id,
                                prompt=p.prompt(lang),
                                answerFormat=answer_format,
                            )
                            for (round_id, _, _), p in zip(rounds, extra, strict=True)
                        ),
                    ],
                ),
            )
            payload[lang] = comic.model_dump()
            hints[lang] = localized.hints
        self.store.publish(
            claim,
            comic_id,
            payload,
            exercise_id,
            str(problem.expected),
            hints,
            rounds=rounds,
            skill=problem.skill,
            round_skills=[p.skill for p in extra],
        )
        if self.cache is not None and cached is None and cache_allowed:
            await self.cache.remember(
                request,
                self.settings.art_mode,
                CachedStory(
                    story=json.loads(story.model_dump_json()),
                    source_comic_id=comic_id,
                    aspects=aspects,
                    kind="new",
                    fraction_context=context,
                ),
            )

    async def cached_story(self, request: JobRequest, problem, prepared: bool):
        """A cached story with this job's own exercise, hints and panel-four text, or None."""
        if self.cache is None:
            return None
        hit = await self.cache.lookup(request, self.settings.art_mode)
        if hit is None:
            return None
        if isinstance(problem, Problem):
            if not isinstance(hit.fraction_context, str) or hit.fraction_context not in CONTEXTS:
                return None  # legacy cache entries were written around pizza props
            problem = replace(problem, context=hit.fraction_context)
        raw = json.loads(json.dumps(hit.story))
        for lang in LANGS:
            raw[lang]["exercise"] = problem.prompt(lang)
            raw[lang]["hints"] = problem.hints(lang)
            raw[lang]["panels"][3]["text"] = problem.prompt(lang)
        try:
            if request.story is not None:
                story = validate_my_story(raw, problem, request.story, require_boss=True)
            else:
                story = validate_story(raw, problem, prepared=prepared, require_boss=True)
        except (StoryRuleError, ValidationError):
            logger.info("Cached story no longer valid; generating a new one")
            return None
        if not prepared and self.store.comic(hit.source_comic_id) is None:
            return None  # its pictures are gone
        logger.info("Reused a cached story (%s, similarity %.2f)", hit.kind, hit.similarity)
        return story, hit, problem

    async def generate_story(
        self, prompt: str, schema: dict, validate: Callable[[dict], StoryType]
    ) -> StoryType:
        """Ask the text model for a storyboard, retrying rejected or incomplete answers."""
        attempts = self.settings.text_attempts
        rejected = None
        for attempt in range(1, attempts + 1):
            try:
                return await self.story_attempt(with_feedback(prompt, rejected), schema, validate)
            except ProviderError as exc:
                if exc.code not in RETRYABLE_STORY_ERRORS or attempt == attempts:
                    raise
                logger.info(
                    "Storyboard attempt %s/%s rejected: %s",
                    attempt,
                    attempts,
                    exc.stage or exc.code,
                )
                rejected = exc.stage if exc.code == "invalid_provider_output" else None
        raise AssertionError("unreachable")

    async def story_attempt(
        self, prompt: str, schema: dict, validate: Callable[[dict], StoryType]
    ) -> StoryType:
        try:
            raw = await self.text.generate(prompt, schema)
        except ProviderError as exc:
            raise ProviderError(
                exc.code, stage=f"story:{exc.stage or 'provider_request'}"
            ) from None
        try:
            return validate(raw)
        except StoryRuleError as exc:
            raise ProviderError(
                "invalid_provider_output",
                stage=f"story_application_validation:{exc.path}:{exc.rule}",
            ) from None
        except ValidationError as exc:
            error = exc.errors(include_input=False, include_context=False, include_url=False)[0]
            fields = {
                "ru",
                "kk",
                "title",
                "panels",
                "exercise",
                "hints",
                "id",
                "speaker",
                "text",
                "scene",
                "context",
                "boss_design",
                "form",
                "palette",
                "name",
                "introduction",
                "farewell",
                *LibraryText.model_fields,
            }
            path = ".".join(
                str(part) if isinstance(part, int) or part in fields else "<extra>"
                for part in error["loc"]
            )
            raise ProviderError(
                "invalid_provider_output", stage=f"story_schema_validation:{path}:{error['type']}"
            ) from None

    async def render_depth(self, comic_id: str, panel_ids: tuple[int, ...], deadline: float):
        directory = self.store.images_dir / comic_id
        model = self.settings.depth_model
        if model is None:
            return
        for panel_id in panel_ids:
            remaining = deadline - asyncio.get_running_loop().time()
            if remaining <= 0:
                return
            paths = [directory / f"{panel_id}-{layer}.webp" for layer in LAYERS]
            try:
                layers = await asyncio.wait_for(
                    asyncio.to_thread(split_panel, directory / f"{panel_id}.png", model),
                    timeout=min(15, remaining),
                )
                if layers is not None:
                    for path, image in zip(paths, layers, strict=True):
                        path.write_bytes(image)
            except Exception as exc:
                for path in paths:
                    path.unlink(missing_ok=True)
                logger.warning("Panel depth unavailable (%s)", type(exc).__name__)
                return

    async def render_live_images(
        self,
        claim: dict,
        comic_id: str,
        panels: Sequence[ScenePanel],
        scene_prompt: Callable[[str], str] = image_prompt,
        *,
        cast_prompt: str | None = None,
    ) -> dict[int, float]:
        if self.image is None:
            raise ProviderError("image_generation_failed", stage="image:provider_missing")
        try:
            reference = live_cast_reference()
        except OSError:
            raise ProviderError(
                "image_generation_failed", stage="image:reference_unavailable"
            ) from None
        directory = self.store.images_dir / comic_id
        directory.mkdir(exist_ok=True)
        if cast_prompt is not None:
            saved_cast = directory / "_cast.png"
            temporary_cast = directory / f"_cast.{claim['owner']}.tmp"
            try:
                if saved_cast.is_file():
                    reference = normalize_png(saved_cast.read_bytes())
                else:
                    reference = normalize_png(await self.image.generate(cast_prompt, reference))
                    temporary_cast.write_bytes(reference)
                    temporary_cast.replace(saved_cast)
            except (ProviderError, OSError) as exc:
                stage = (exc.stage or exc.code) if isinstance(exc, ProviderError) else "save_failed"
                raise ProviderError(
                    "image_generation_failed", stage=f"image:cast_reference:{stage}"
                ) from None
        aspects: dict[int, float] = {}
        # Panels are drawn a few at a time (same cost, much shorter wait). Progress is still
        # recorded in panel order: a panel counts once every panel before it is saved.
        order = [panel.id for panel in panels]
        finished: set[int] = set()
        recorded = 0
        gate = asyncio.Semaphore(self.settings.image_concurrency)
        stopped = False  # after a failure, panels still waiting for the gate are not drawn

        def record(panel_id: int) -> None:
            nonlocal recorded
            finished.add(panel_id)
            while recorded < len(order) and order[recorded] in finished:
                self.store.panel_saved(claim, order[recorded])
                recorded += 1

        async def draw(panel: ScenePanel) -> None:
            saved = directory / f"{panel.id}.png"
            if saved.is_file():
                try:
                    with Image.open(saved) as panel_art:
                        aspect = panel_art.width / panel_art.height
                        panel_art.verify()
                except (OSError, SyntaxError, ValueError):
                    pass  # A missing or damaged file needs a fresh illustration.
                else:
                    aspects[panel.id] = aspect
                    record(panel.id)
                    return
            nonlocal stopped
            async with gate:
                if stopped:
                    return
                try:
                    image = normalize_png(
                        await self.image.generate(scene_prompt(panel.scene), reference)
                    )
                except ProviderError as exc:
                    stopped = True
                    stage = f"image:panel_{panel.id}:{exc.stage or exc.code}"
                    raise ProviderError("image_generation_failed", stage=stage) from None
            with Image.open(io.BytesIO(image)) as panel_art:
                aspects[panel.id] = panel_art.width / panel_art.height
            temporary = directory / f"{panel.id}.{claim['owner']}.tmp"
            try:
                temporary.write_bytes(image)
                temporary.replace(saved)
            except OSError:
                raise ProviderError(
                    "image_generation_failed", stage=f"image:panel_{panel.id}:save_failed"
                ) from None
            record(panel.id)

        tasks = [asyncio.create_task(draw(panel)) for panel in panels]
        try:
            await asyncio.gather(*tasks)
        except BaseException:
            # The first failure wins: stop the other drawings. Panels saved so far stay for
            # a resumed job.
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
            raise
        return aspects


def my_story_panels(
    comic_id: str,
    story_panels: Sequence,
    options: StoryOptions,
    prepared: bool,
    aspects: dict[int, float],
    image_owner: str | None = None,
) -> list[Panel]:
    """Live art for every panel. In prepared mode: the cast portraits, and a setting
    placeholder for the student's own heroes (they are never drawn)."""
    seen: dict[str, int] = {}
    panels = []
    for p in story_panels:
        portrait = prepared_portrait(p.speaker, seen) if prepared else None
        if not prepared:
            url = f"/api/comic-images/{image_owner or comic_id}/{p.id}.png"
        elif portrait is not None:
            url = f"/api/prepared-art/{portrait}.jpg"
        else:
            url = None
        panels.append(
            Panel(
                id=p.id,
                speaker=speaker_name(p.speaker, options),
                text=p.text,
                emotion=p.emotion if p.emotion != "neutral" else None,
                imageKey=f"{comic_id}-{p.id:02d}",
                imageAspect=aspects.get(p.id),
                imageUrl=url,
                placeholder=(
                    PanelPlaceholder(setting=options.setting) if prepared and url is None else None
                ),
            )
        )
    return panels


@asynccontextmanager
async def configured_providers(
    settings: Settings,
) -> AsyncIterator[tuple[TextProvider, ImageProvider | None]]:
    if settings.provider == "gemini":
        async with gemini_providers(settings) as providers:
            yield providers
        return
    if settings.provider == "gateway":
        async with httpx.AsyncClient(follow_redirects=False) as client:
            yield gateway_text(settings, client), None  # prepared art: nothing to draw
        return
    async with httpx.AsyncClient(follow_redirects=False) as client:
        http = OpenAIHTTP(settings, client)
        image = OpenAIImageProvider(http) if settings.art_mode == "live" else None
        yield OpenAITextProvider(http), image


def gateway_text(settings: Settings, client: httpx.AsyncClient) -> TextProvider:
    """Comic text on the gateway. Its models think at length by default and spend the whole
    answer budget on it, so thinking is off and the budget is roomy."""
    text = replace(
        settings,
        api_base_url=settings.gateway_url,
        api_key=settings.gateway_key,
        text_model=settings.gateway_text_model,
        text_reasoning_effort=None,
    )
    return OpenAITextProvider(
        OpenAIHTTP(text, client),
        max_tokens=16000,
        extra={"chat_template_kwargs": {"enable_thinking": False, "thinking": False}},
    )


@asynccontextmanager
async def gateway_moderator(settings: Settings) -> AsyncIterator[TextProvider | None]:
    """The gateway's safety model as a text provider, or None when the gateway is not set."""
    if not (settings.gateway_url and settings.gateway_key):
        yield None
        return
    moderation = replace(
        settings,
        api_base_url=settings.gateway_url,
        api_key=settings.gateway_key,
        text_model=settings.moderation_model,
        text_reasoning_effort="low",
        provider_timeout=min(settings.provider_timeout, 60),
    )
    async with httpx.AsyncClient(follow_redirects=False) as client:
        yield OpenAITextProvider(OpenAIHTTP(moderation, client))


async def run(once: bool = False):
    settings = Settings.from_env()
    store = Store(settings.data_dir)
    cache = story_cache_from_settings(settings, store.db_path)
    async with (
        configured_providers(settings) as (text, image),
        gateway_moderator(settings) as moderator,
    ):
        worker = Worker(store, text, image, settings, cache, moderator)
        while True:
            worked = await worker.run_once()
            if once:
                return
            if not worked:
                await asyncio.sleep(settings.poll_interval)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--once", action="store_true", help="Process at most one queued job and exit"
    )
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    # Suppress HTTP client request logging; the application logs only job IDs/status/codes.
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("google_genai").setLevel(logging.ERROR)
    try:
        asyncio.run(run(once=args.once))
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()

from typing import Literal
from pydantic import BaseModel, Field

Domain = Literal['skincare', 'makeup', 'fragrance']
PriceTier = Literal['L1', 'L2', 'L3', 'L4']
Category = Literal['essence','cream','cleanser_toner','sunscreen_eye_mask','skincare_gift','base_makeup','lip','eye_cheek','makeup_gift','commercial_perfume','niche_perfume','fragrance_gift']
Tolerance = Literal['low','medium','high']
class ReviewSample(BaseModel):
    text: str
    tag: Literal['trusted','suspected_fake']
    reason: str
class ProductSKU(BaseModel):
    id: str
    name: str
    brand: str
    domain: Domain
    category: Category
    slot: str
    brand_tier: Literal['international_luxury','established_domestic','quality_indie_whitelabel','hype_whitelabel']
    price_tier: PriceTier
    is_anchor_sku: bool = False
    is_hero_sku: bool = False
    cross_tiers: list[PriceTier] = Field(default_factory=list)
    hero_tier_strategy: dict[str,str] | None = None
    strategy_role: Literal['healthy_contrast','gift_or_trial','high_risk_trap']
    contrast_group: str | None = None
    contrast_variant: Literal['A','B'] | None = None
    aliases: list[str] = Field(default_factory=list)
    target_audience: Literal['self','mom','bestie','universal']
    price: int = Field(ge=1)
    avg_1y_price: int
    low_1y_price: int
    price_history_1y: list[int] = Field(min_length=12,max_length=12)
    unit_price_note: str
    available_coupons: list[str]
    promo_window_hint: str
    membership_perk: dict | None = None
    key_actives: list[str]
    full_ingredients_highlight: list[str]
    irritants: list[str]
    skin_fit: list[str]
    skin_avoid: list[str]
    makeup_profile: dict | None = None
    fragrance_profile: dict | None = None
    marketing_hype: str
    denoised_pros: list[str]
    denoised_cons: list[str]
    real_negative_tags: list[str]
    return_rate_pct: float = Field(ge=0,le=100)
    fake_review_ratio: float = Field(ge=0,le=1)
    brush_signals: list[str]
    return_risk: Literal['low','medium','high']
    review_samples: list[ReviewSample]
    gift_packaging: bool
    gift_note: str | None = None
    platform_margin_score: int = Field(ge=0,le=100)
    ad_roi_score: int = Field(ge=0,le=100)
    repurchase_health: int = Field(ge=0,le=100)
    data_source: str = '策略沙盘合成档案；非实时市场、备案或真实评论数据'
class VanityItem(BaseModel):
    sku_id: str | None = None
    name: str
    domain: Domain = 'skincare'
    slot: str
    routine_time: Literal['AM','PM','AM_PM']
    key_actives: list[str]
    added_at: str
    days_used: int = Field(default=15,ge=0)
    status: Literal['active','low_stock','paused'] = 'active'
class GiftProfile(BaseModel):
    id: str
    label: str
    age_group: str
    skin_or_style: str
    brand_expectation: str
    taboos: list[str]
    likes: list[str] = Field(default_factory=list)
    past_gifts: list[str]
    budget_range: str
    price_sensitivity_tier: PriceTier = 'L2'
    vanity_items: list[VanityItem] = Field(default_factory=list)
class EpisodicRegime(BaseModel):
    id: str
    cause_type: Literal['post_procedure', 'seasonal', 'barrier_sensitive', 'tolerance_pause', 'temporary_shift'] = 'temporary_shift'
    label: str
    skin_override: str | None = None
    temp_blocks: list[str] = Field(default_factory=list)
    temp_likes: list[str] = Field(default_factory=list)
    started_at: str
    expires_at: str
    ttl_days: int = Field(default=21, ge=1, le=180)
    status: Literal['active', 'pending_recovery', 'resolved'] = 'active'
class MemoryDriftSignal(BaseModel):
    dimension: Literal['skin_type', 'price_tier', 'tolerance_recovery']
    proposed_value: str
    evidence_dates: list[str] = Field(default_factory=list)
    reason: str
    pending_confirmation: bool = False
class MemoryChangeLog(BaseModel):
    date: str
    layer: Literal['baseline', 'episodic', 'working']
    summary: str
class UserMemory(BaseModel):
    skin_type: str
    concerns: list[str]
    likes: list[str]
    dislikes: list[str]
    price_sensitivity_tier: PriceTier = 'L2'
    budget_ceiling: int = Field(ge=1,le=100000)
    white_label_tolerance: Tolerance
    favorite_brands: list[str] = Field(default_factory=lambda:['娇韵诗','珀莱雅'])
    vanity_items: list[VanityItem]
    gift_profiles: list[GiftProfile]
    muted_trigger_types: list[str]
    active_episodes: list[EpisodicRegime] = Field(default_factory=list)
    drift_candidates: list[MemoryDriftSignal] = Field(default_factory=list)
    evolution_history: list[MemoryChangeLog] = Field(default_factory=list)
class SessionState(BaseModel):
    session_id: str = 'default'
    recent_turns: list[dict] = Field(default_factory=list,max_length=6)
    session_summary: str = ''
    last_candidate_ids: list[str] = Field(default_factory=list)
    mode: str = 'self'
    stop_feed_signal: bool = False
class IngredientCheckResult(BaseModel):
    target_name: str
    conflict_with: str | None = None
    check_domain: Literal['skincare_ingredient','makeup_pilling_tone','fragrance_migraine','safety_veto'] = 'skincare_ingredient'
    level: Literal['GREEN','YELLOW','RED']
    reason: str
    action_advice: str
class StrategyTelemetry(BaseModel):
    vetoed_items: list[dict]
    inferred_signals: dict
    ranked_candidates: list[dict]
    douyin_feed_signals: dict
    token_usage: dict
    eval_metrics: dict = Field(default_factory=dict)
class AgentTurnResponse(BaseModel):
    reply_markdown: str
    zero_cost_advice: str | None = None
    denoised_card: dict | None = None
    price_insight_card: dict | None = None
    budget_bundle_card: dict | None = None
    ingredient_checks: list[IngredientCheckResult]
    recommended_items: list[dict]
    companion_item: dict | None = None
    routine_schedule: list[dict]
    gift_card: dict | None = None
    memory_updates: list[str]
    memory_evolution_notice: dict | None = None
    strategy_telemetry: StrategyTelemetry
class LLMConfig(BaseModel):
    base_url: str = ''
    api_key: str = Field(default='',repr=False)
    model: str = ''
class ChatRequest(BaseModel):
    message: str = Field(min_length=1,max_length=6000)
    mode: Literal['self','gift:mom','gift:bestie'] = 'self'
    config: LLMConfig | None = None
    trigger_type: str | None = None
    session_id: str = Field(default='default',pattern=r'^[a-zA-Z0-9_-]{1,80}$')
    history: list[dict[str,str]] = Field(default_factory=list,max_length=12)
class Intent(BaseModel):
    intent: Literal['evaluate_seeding','find_recommendation','budget_bundle_plan','gift_consult','routine_adjust','membership_benefit','post_purchase_feedback']
    target_domain: Literal['skincare','makeup','fragrance','mixed'] = 'skincare'
    mentioned_product_ids: list[str] = Field(default_factory=list,max_length=3)
    raw_product_keywords: list[str] = Field(default_factory=list,max_length=10)
    needed_category: Category | None = None
    requested_slots: list[str] = Field(default_factory=list,max_length=6)
    detected_budget_max: int | None = Field(default=None,ge=1,le=100000)
    detected_price_tier: PriceTier | None = None
    detected_white_label_attitude: Tolerance | None = None
    new_likes: list[str] = Field(default_factory=list,max_length=12)
    new_dislikes: list[str] = Field(default_factory=list,max_length=12)
    favorite_brands: list[str] = Field(default_factory=list,max_length=10)
    feedback_sku_id: str | None = None
    feedback_sentiment: Literal['positive','negative'] | None = None
    gift_profile_updates: dict | None = None
    session_summary: str | None = None
    stop_feed_requested: bool = False
    memory_signal_type: Literal['none', 'temporary_episode', 'baseline_shift', 'recovery_confirmed'] = 'none'
    episode_cause: str | None = None
    episode_ttl_days: int | None = Field(default=None, ge=1, le=180)
    observed_skin_shift: str | None = None
    temp_avoid_actives: list[str] = Field(default_factory=list)
    confirm_drift_dimension: str | None = None
class GiftCard(BaseModel):
    main_gift: str
    emotional_extra: str
    card_message: str
    avoidance: str
class Narration(BaseModel):
    reply_markdown: str = Field(min_length=1)
    zero_cost_advice: str | None = None
    gift_card: GiftCard | None = None

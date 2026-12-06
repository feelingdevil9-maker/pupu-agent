"""Three-tier dynamic evolving memory resolver: Baseline + Episodic TTL Overlay + Drift Gate."""
from datetime import date, timedelta
import re
from backend.schemas import EpisodicRegime, MemoryChangeLog, MemoryDriftSignal, UserMemory

HIGH_POTENCY_ACTIVES = ['水杨酸', '果酸', '复合酸', '强剥脱酸', '视黄醇', 'A醇', '高浓度VC', '原型VC']
BARRIER_LIKES = ['神经酰胺', '泛醇']
TIER_CALIBRATED_BUDGET = {'L1': 149, 'L2': 350, 'L3': 1500, 'L4': 4000}


def _today_str(today: date | None = None) -> str:
    return (today or date.today()).isoformat()


def _preserve_tone_suffix(baseline_skin: str) -> str:
    m = re.search(r'肤色[^）)]*', baseline_skin or '')
    return m.group(0) if m else '肤色自然黄一白'


def _normalize_skin_baseline(observed: str, old_skin: str) -> str:
    tone = _preserve_tone_suffix(old_skin)
    clean = observed.strip('（）() ')
    if '肤色' in clean:
        return clean
    return f'{clean}（{tone}）'


def resolve_effective_profile(memory: UserMemory, today: date | None = None) -> dict:
    """Merge slow baseline profile with active TTL episodic regimes without mutating baseline."""
    now_iso = _today_str(today)
    active_eps: list[EpisodicRegime] = []
    pending_recovery: list[EpisodicRegime] = []

    for ep in memory.active_episodes:
        if ep.status == 'active' and ep.expires_at < now_iso:
            ep.status = 'pending_recovery'
        if ep.status == 'active':
            active_eps.append(ep)
        elif ep.status == 'pending_recovery':
            pending_recovery.append(ep)

    tone = _preserve_tone_suffix(memory.skin_type)
    base_short = memory.skin_type.split('（')[0]
    effective_skin = memory.skin_type
    for ep in active_eps:
        if ep.skin_override:
            effective_skin = f'{ep.skin_override}（原基线：{base_short}；{tone}）'

    temp_blocks = [tag for ep in active_eps for tag in ep.temp_blocks]
    temp_likes = [tag for ep in active_eps for tag in ep.temp_likes]
    return {
        'effective_skin': effective_skin,
        'effective_dislikes': list(dict.fromkeys([*memory.dislikes, *temp_blocks])),
        'effective_likes': list(dict.fromkeys([*memory.likes, *temp_likes])),
        'active_episodes': active_eps,
        'pending_recovery': pending_recovery,
    }


def _infer_cause_and_ttl(cause_text: str, explicit_ttl: int | None) -> tuple[str, str, int]:
    text = cause_text or ''
    if any(k in text for k in ['医美', '光子', '热玛吉', '水光', '激光', '点阵']):
        return 'post_procedure', '医美后屏障修护期', explicit_ttl or 21
    if any(k in text for k in ['换季', '秋冬', '入冬', '刮风', '升温']):
        return 'seasonal', '换季阶段性状态波动', explicit_ttl or 30
    if any(k in text for k in ['停酸', '耐受', '猛药', '高功效']):
        return 'tolerance_pause', '功效成分暂缓期', explicit_ttl or 14
    return 'barrier_sensitive', text or '近期屏障偏弱修护期', explicit_ttl or 14


def apply_evolving_memory(memory: UserMemory, intent, target: str, message: str, today: date | None = None) -> tuple[list[str], dict | None]:
    """Update episodic regimes or baseline drift signals cleanly based on signal causality."""
    if target != 'self':
        return [], None

    now = today or date.today()
    now_iso = now.isoformat()
    resolved_before = resolve_effective_profile(memory, now)
    updates: list[str] = []
    notice: dict | None = None
    sig = getattr(intent, 'memory_signal_type', 'none')

    if sig == 'recovery_confirmed':
        cleared = []
        for ep in memory.active_episodes:
            if ep.status in ('active', 'pending_recovery'):
                ep.status = 'resolved'
                cleared.append(ep.label)
        if cleared:
            summary = f"已确认恢复稳定，结束情景状态「{'、'.join(cleared)}」并解锁常规功效成分"
            memory.evolution_history.append(MemoryChangeLog(date=now_iso, layer='episodic', summary=summary))
            updates.append(summary)
            notice = {'type': 'recovery_resolved', 'resolved_labels': cleared, 'summary': summary}
        return updates, notice

    if sig == 'temporary_episode':
        cause_type, label, ttl = _infer_cause_and_ttl(intent.episode_cause or message, intent.episode_ttl_days)
        expires = (now + timedelta(days=ttl)).isoformat()
        temp_blocks = list(dict.fromkeys(intent.temp_avoid_actives or HIGH_POTENCY_ACTIVES))
        skin_ovr = intent.observed_skin_shift or '临时偏干敏（屏障修护期）'
        existing = next((ep for ep in memory.active_episodes if ep.cause_type == cause_type and ep.status != 'resolved'), None)
        if existing:
            existing.label = label
            existing.skin_override = skin_ovr
            existing.temp_blocks = temp_blocks
            existing.expires_at = expires
            existing.ttl_days = ttl
            existing.status = 'active'
            ep = existing
        else:
            ep = EpisodicRegime(
                id=f'ep-{now_iso}-{cause_type}',
                cause_type=cause_type,
                label=label,
                skin_override=skin_ovr,
                temp_blocks=temp_blocks,
                temp_likes=BARRIER_LIKES,
                started_at=now_iso,
                expires_at=expires,
                ttl_days=ttl,
                status='active',
            )
            memory.active_episodes.append(ep)
        summary = f"记为{ttl}天临时情景「{label}」（不改写长期基线，到期自动探针复核）"
        memory.evolution_history.append(MemoryChangeLog(date=now_iso, layer='episodic', summary=summary))
        updates.append(summary)
        notice = {'type': 'episode_active', 'label': ep.label, 'expires_at': ep.expires_at, 'temp_blocks': ep.temp_blocks, 'baseline_preserved': memory.skin_type.split('（')[0]}
        return updates, notice

    if sig == 'baseline_shift':
        proposed_skin = intent.observed_skin_shift or ('干皮/混干轻敏肌' if any(k in message for k in ['干皮', '混干', '一直干', '偏干']) else None)
        explicit_perm = bool(
            intent.confirm_drift_dimension
            or any(w in message for w in ['以后都', '一直是', '彻底变', '长期变', '搬到北方', '年龄增长', '确认转', '确认更新'])
        )
        if proposed_skin:
            cand = next((c for c in memory.drift_candidates if c.dimension == 'skin_type' and c.proposed_value == proposed_skin), None)
            if cand and now_iso not in cand.evidence_dates:
                cand.evidence_dates.append(now_iso)
            elif not cand:
                cand = MemoryDriftSignal(dimension='skin_type', proposed_value=proposed_skin, evidence_dates=[now_iso], reason='长期肤质变化信号', pending_confirmation=True)
                memory.drift_candidates.append(cand)

            if explicit_perm or len(cand.evidence_dates) >= 2:
                old_short = memory.skin_type.split('（')[0]
                memory.skin_type = _normalize_skin_baseline(proposed_skin, memory.skin_type)
                memory.drift_candidates = [c for c in memory.drift_candidates if c.dimension != 'skin_type']
                summary = f"长期基线演化：肤质由「{old_short}」晋升为「{memory.skin_type.split('（')[0]}」"
                memory.evolution_history.append(MemoryChangeLog(date=now_iso, layer='baseline', summary=summary))
                updates.append(summary)
                notice = {'type': 'baseline_promoted', 'dimension': 'skin_type', 'from': old_short, 'to': memory.skin_type.split('（')[0], 'summary': summary}
            else:
                updates.append(f"记录长期肤质漂移候选「{proposed_skin}」（待再次印证或确认后更新基线）")
                notice = {'type': 'drift_pending_confirmation', 'dimension': 'skin_type', 'proposed_value': proposed_skin, 'prompt': f'检测到疑似长期肤质变化（{proposed_skin}），暂未覆盖原基线；若属永久改变可回复“确认转{proposed_skin}”。'}
            return updates, notice

    if resolved_before['pending_recovery']:
        ep = resolved_before['pending_recovery'][0]
        notice = {
            'type': 'recovery_probe',
            'label': ep.label,
            'expired_at': ep.expires_at,
            'prompt': f'上次的「{ep.label}」已过 {ep.ttl_days} 天周期，最近皮肤恢复稳定了吗？回复“已恢复稳定”即可重新解锁常规功效搭配。',
        }
    return updates, notice

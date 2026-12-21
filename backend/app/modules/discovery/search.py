"""One snapshot for visibility, ranking, pagination and card fields."""

from sqlalchemy import (
    ARRAY,
    Boolean,
    DateTime,
    Float,
    String,
    Uuid,
    bindparam,
    literal_column,
    select,
    text,
)

from app.core.security import now
from app.modules.events.public import visible_ids

from .filters import bounds, contextual, normalize
from .models import LIVE
from .models import VECTOR as INDEX_VECTOR

VECTOR = INDEX_VECTOR.replace("coalesce(description", "coalesce(e.description")

# Explicit projection by kind. No arbitrary JSON traversal or itinerary data.
DOMAIN = """case program_config->>'kind'
when 'mun' then concat_ws(' ','MUN',details->>'Committees',details->>'Agenda')
when 'hackathon' then 'hackathon ' || coalesce(details->>'Tracks','')
when 'sports' then details->>'Discipline'
when 'academic' then details->>'Subject'
when 'entertainment' then details->>'Show format'
when 'marathon' then concat_ws(' ',details->>'Distance (km)','km marathon')
when 'excursion' then 'field trip excursion'
end"""
DISTANCE = """12742 * asin(sqrt(least(1.0,
 power(sin(radians(v.latitude-:lat)/2),2) +
 cos(radians(:lat))*cos(radians(v.latitude))*power(sin(radians(v.longitude-:lon)/2),2))))"""
ORDERS = {
    "relevance": "rank_score desc",
    "soon": "start_at",
    "recent": "published_at desc",
    "featured": "published_at desc",
    "distance": "distance",
    "saved": "saved_at desc",
    "recommended": "round_number,affinity desc",
    "trending": "heat desc",
}
CONDITIONS = {
    "event_format": "e.event_format=:event_format",
    "institution_id": "i.id=:institution_id",
    "category_id": ":category_id=any(c.ids)",
    "artist_id": ":artist_id=any(a.ids)",
    "genre_id": ":genre_id=any(a.genres)",
    "city": "lower(i.city)=lower(:city)",
    "audience": "coalesce(program_config->>'audience','standard')=:audience",
    "participation": "e.registration_mode=:participation",
    "level": "coalesce(jsonb_array_length(el.criteria->'levels'),0)=0 OR jsonb_exists(el.criteria->'levels',:level)",
    "consent": "e.guardian_consent_required=:consent",
}


def bind_type(key):
    if key == "category_ids":
        return ARRAY(Uuid)
    if key in {"lat", "lon", "km"}:
        return Float
    if key in {"hi", "lo"}:
        return DateTime(timezone=True)
    if key == "consent":
        return Boolean
    return Uuid if key.endswith("_id") or key == "uid" else String


def statement(f, uid=None, clock=None):
    f = contextual(f)
    scope = visible_ids().cte("permitted")
    values = {"uid": uid}
    where = [LIVE, "e.end_at>now()"]
    after = []
    for name, sql in CONDITIONS.items():
        value = getattr(f, name)
        if value is not None and value != "":
            values[name] = value
            where.append("(" + sql + ")")
    if f.category_ids:
        where.append("c.ids && :category_ids")
        values["category_ids"] = f.category_ids
    lo, hi = bounds(f, clock or now())
    if lo:
        where.append("e.start_at>=:lo")
        values["lo"] = lo
    if hi:
        where.append("e.start_at<:hi")
        values["hi"] = hi
    distance = "null::float"
    if f.lat is not None:
        distance = DISTANCE
        values.update(lat=f.lat, lon=f.lon)
        where.append(
            "v.latitude is not null and v.longitude is not null and e.event_format <> 'online'"
        )
        if f.km:
            where.append(
                "v.latitude between :lat - cast(:km as float)/110.0 and :lat + cast(:km as float)/110.0"
            )
            values["km"] = f.km
            after.append("distance<=:km")
    if f.sort == "saved":
        where.append("s.target_id is not null")
    if f.sort == "featured":
        where.append("poster.id is not null")
    if f.sort == "trending":
        after.append("heat>0")
    rank = "0"
    if f.q:
        query = normalize(f.q)
        # Regex normalization removes all tsquery operators supplied by callers.
        values.update(q=query, ts=" & ".join(w + ":*" for w in query.split()))
        words = "to_tsquery('simple',:ts)"
        where.append(f"""(e.id in (select id from events where {LIVE} and (({INDEX_VECTOR}) @@ {words} or title %> :q)) or
        to_tsvector('simple',concat_ws(' ',title,c.names,a.names,i.name,i.city,v.name,
        event_format,{DOMAIN},short_description,e.description)) @@ {words} or
        (length(:q)>=4 and word_similarity(:q,concat_ws(' ',title,c.names,a.names,i.name,i.city,{DOMAIN}))>=0.40))""")
        rank = f"""case when lower(title)=:q then 200 when lower(title) like :q || '%' then 100 else 0 end
        + case when ({VECTOR}) @@ {words} then 20 else 0 end
        + 10*ts_rank_cd(({VECTOR}),{words},32)
        + 20*word_similarity(:q,coalesce(c.names,'')) + 16*word_similarity(:q,coalesce(a.names,''))
        + 12*greatest(word_similarity(:q,i.name),word_similarity(:q,coalesce(i.city,''))) + 10*word_similarity(:q,coalesce({DOMAIN},''))
        + 8*word_similarity(:q,title)"""
    # Only fixed SQL fragments are interpolated. Values remain driver binds.
    source = f"""
    (with cards as (
    select e.id,e.slug||'-'||e.id as key,e.title,e.start_at,e.end_at,e.published_at,e.event_format,
        i.id institution_id,i.name institution,i.city,v.name venue,poster.id poster,
        c.labels categories,a.performers,e.registration_mode,e.guardian_consent_required,
        e.minimum_age,e.maximum_age,s.created_at saved_at,
        ({rank}) rank_score, {distance} distance,
        coalesce(c.interested,(select min(t.topic) from user_interests t
          where t.user_id=:uid and t.topic is not null and
          to_tsvector('simple',concat_ws(' ',e.title,c.names,a.names,{DOMAIN})) @@ plainto_tsquery('simple',t.topic))) interested,
        a.followed,h.user_id is not null host_follow,
        coalesce(pop.heat,0) heat
    from events e join permitted p on p.id=e.id join institutions i on i.id=e.institution_id
    left join venues v on e.venue_id=v.id
    cross join lateral (select e.program_config->'details' as details) d
    left join event_eligibility el on el.event_id=e.id
    left join saved_events s on s.target_id=e.id and s.user_id=:uid
    left join institution_followers h on h.target_id=i.id and h.user_id=:uid
    left join lateral (select m.id from event_media m where m.event_id=e.id and m.media_type='poster'
        order by m.display_order,m.id limit 1) poster on true
    cross join lateral (
        select array_agg(k.id) ids,array_agg(k.name order by k.name) labels,
        string_agg(case when k.name='Model United Nations' then 'MUN Model United Nations' else k.name end,' ') names,
        min(k.name) filter(where u.user_id is not null) interested
        from event_categories ec join categories k on ec.category_id=k.id
        left join user_interests u on u.target_id=k.id and u.user_id=:uid where ec.event_id=e.id
    ) c
    cross join lateral (
        select array_agg(r.id) ids,array_agg(g.id) genres,
        string_agg(concat_ws(' ',b.snapshot->>'name',g.name),' ') names,
        array_agg(distinct b.snapshot->>'name' order by b.snapshot->>'name') performers,
        min(b.snapshot->>'name') filter(where af.user_id is not null) followed
        from event_artists b join artists r on r.id=b.artist_id and r.status='verified'
        left join artist_followers af on af.target_id=r.id and af.user_id=:uid
        left join artist_genres ag on ag.artist_id=r.id
        left join genres g on g.id=ag.genre_id and g.active and jsonb_exists(b.snapshot->'genres',g.name)
        where b.event_id=e.id and b.announcement_status='announced'
    ) a
    left join lateral (
        select least(10,sum(exp(-extract(epoch from now()-z.created_at)/259200.0))) heat
        from saved_events z where z.target_id=e.id and z.created_at>=now()-interval '7 days'
        having count(*)>=3
    ) pop on true
    where {" and ".join(where)}
    ), scored as (
        select *,case when interested is not null then 40 else 0 end
        + case when followed is not null then 35 else 0 end
        + case when host_follow then 25 else 0 end + heat
        + 10/(1+greatest(0,extract(epoch from start_at-now()))/604800)
        + 5/(1+greatest(0,extract(epoch from now()-published_at))/604800) affinity
        from cards where {" and ".join(after) or "true"}
    )
    select * from scored) results"""
    diversity = (
        "row_number() over(partition by categories[1] order by affinity desc,start_at,id)"
        if f.sort == "recommended"
        else "1"
    )
    stmt = (
        select(
            literal_column("results.*"), literal_column(diversity).label("round_number")
        )
        .select_from(
            text(source).bindparams(*(bindparam(k, type_=bind_type(k)) for k in values))
        )
        .add_cte(scope)
        .order_by(text(ORDERS[f.sort] + ",start_at,id"))
        .limit(f.limit + 1)
        .offset(f.offset)
    )
    return stmt, values


def card(row, f):
    data = dict(row)
    reasons = []
    if data.pop("interested"):
        reasons.append("Matches your interest in " + row["interested"])
    if data.pop("followed"):
        reasons.append("You follow " + row["followed"])
    if data.pop("host_follow"):
        reasons.append("You follow " + row["institution"])
    if f.city:
        reasons.append("In " + row["city"])
    data["saved"] = data.pop("saved_at") is not None
    data["reasons"] = reasons or [
        "Upcoming in " + (row["categories"] or ["campus events"])[0]
    ]
    for key in ("rank_score", "heat", "affinity", "round_number", "published_at"):
        data.pop(key)
    return data


async def search(db, f, uid=None):
    stmt, values = statement(f, uid)
    rows = (await db.execute(stmt, values)).mappings().all()
    return {
        "items": [card(row, f) for row in rows[: f.limit]],
        "more": len(rows) > f.limit and f.offset + f.limit <= 5000,
    }

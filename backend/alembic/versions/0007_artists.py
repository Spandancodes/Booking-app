from alembic import op

revision = "0007"
down_revision = "0006"


def upgrade():
    op.execute("""CREATE TABLE artists (
    name VARCHAR NOT NULL,
    slug VARCHAR NOT NULL,
    artist_type VARCHAR NOT NULL,
    biography VARCHAR NOT NULL,
    institution_id UUID NOT NULL,
    created_by UUID NOT NULL,
    status VARCHAR NOT NULL,
    version INTEGER NOT NULL,
    storage_key VARCHAR,
    checksum VARCHAR,
    content_type VARCHAR,
    id UUID NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    PRIMARY KEY (id),
    CHECK (status in ('pending','verified','rejected','archived') and version>0 and btrim(name)<>''),
    UNIQUE (slug),
    FOREIGN KEY(institution_id) REFERENCES institutions (id),
    FOREIGN KEY(created_by) REFERENCES users (id),
    UNIQUE (storage_key)
)""")
    op.execute("""CREATE INDEX artist_search ON artists (status, artist_type, name)""")
    op.execute("""CREATE INDEX ix_artists_institution_id ON artists (institution_id)""")
    op.execute("""CREATE TABLE genres (
    name VARCHAR NOT NULL,
    slug VARCHAR NOT NULL,
    parent_genre_id UUID,
    active BOOLEAN NOT NULL,
    version INTEGER NOT NULL,
    id UUID NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    PRIMARY KEY (id),
    CHECK (version>0 AND parent_genre_id<>id),
    UNIQUE (name),
    UNIQUE (slug),
    FOREIGN KEY(parent_genre_id) REFERENCES genres (id)
)""")
    op.execute("""CREATE TABLE artist_genres (
    artist_id UUID NOT NULL,
    genre_id UUID NOT NULL,
    PRIMARY KEY (artist_id, genre_id),
    FOREIGN KEY(artist_id) REFERENCES artists (id),
    FOREIGN KEY(genre_id) REFERENCES genres (id)
)""")
    op.execute("""CREATE INDEX ix_artist_genres_genre_id ON artist_genres (genre_id)""")

    op.create_unique_constraint("uq_artist_submission","artists",["institution_id","created_by","name","artist_type"])
    seed(op.get_bind())


from uuid import uuid5, NAMESPACE_URL
from sqlalchemy import text
import re

music = "DJ nights|EDM festivals|Techno events|House music events|Live concerts|Bollywood nights|Hip-hop events|Indie music|Acoustic performances|Battle of the bands".split(
    "|"
)
culture = "College cultural festivals|Dance competitions|Fashion shows|Theatre|Stand-up comedy|Open mic events|Talent shows|Freshers events|Farewell events".split(
    "|"
)
genres = "Electronic|EDM|Techno|House|Deep house|Progressive house|Trance|Drum and bass|Dubstep|Bollywood|Commercial|Hip-hop|R&B|Pop|Rock|Indie|Acoustic|Jazz|Classical|Fusion|Regional music".split(
    "|"
)


def seed(db):
    for name in music + culture + genres:
        genre = name in genres
        parent = (
            (
                "House"
                if name in genres[4:6]
                else "Electronic"
                if name in genres[1:9]
                else None
            )
            if genre
            else ("Music and DJ events" if name in music else "Cultural festivals")
        )
        db.execute(
            text(
                """INSERT INTO genres(id,name,slug,parent_genre_id,active,version) VALUES (:id,:name,:slug,(select id from genres where name=:parent),true,1) ON CONFLICT DO NOTHING"""
                if genre
                else """INSERT INTO categories(id,name,slug,parent_id) VALUES (:id,:name,:slug,(select id from categories where name=:parent)) ON CONFLICT DO NOTHING"""
            ),
            dict(
                id=uuid5(NAMESPACE_URL, "campus/0007/" + name),
                name=name,
                slug=re.sub("[^a-z0-9]+", "-", name.lower()),
                parent=parent,
            ),
        )


def downgrade():
    for name in music + culture:
        op.get_bind().execute(
            text(
                "DELETE FROM categories WHERE id=:id AND NOT EXISTS (SELECT FROM event_categories WHERE category_id=:id) AND NOT EXISTS (SELECT FROM categories WHERE parent_id=:id)"
            ),
            dict(id=uuid5(NAMESPACE_URL, "campus/0007/" + name)),
        )
    op.drop_table("artist_genres")
    op.drop_table("genres")
    op.drop_table("artists")

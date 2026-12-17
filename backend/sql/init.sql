BEGIN;

CREATE TABLE alembic_version (
    version_num VARCHAR(32) NOT NULL, 
    CONSTRAINT alembic_version_pkc PRIMARY KEY (version_num)
);

-- Running upgrade  -> 0001_init

CREATE TABLE users (
    id UUID NOT NULL, 
    openid VARCHAR(64) NOT NULL, 
    nickname VARCHAR(64), 
    avatar_url VARCHAR(512), 
    prefs JSONB DEFAULT '{}'::jsonb NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    PRIMARY KEY (id)
);

CREATE UNIQUE INDEX ix_users_openid ON users (openid);

CREATE TABLE conversations (
    id UUID NOT NULL, 
    user_id UUID, 
    title VARCHAR(128), 
    summary TEXT, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE SET NULL
);

CREATE INDEX ix_conversations_user_id ON conversations (user_id);

CREATE TABLE messages (
    id UUID NOT NULL, 
    conversation_id UUID NOT NULL, 
    role VARCHAR(16) NOT NULL, 
    content TEXT DEFAULT '' NOT NULL, 
    payload JSONB, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(conversation_id) REFERENCES conversations (id) ON DELETE CASCADE
);

CREATE INDEX ix_messages_conversation_id ON messages (conversation_id);

CREATE TABLE trips (
    id UUID NOT NULL, 
    user_id UUID, 
    conversation_id UUID, 
    title VARCHAR(128) NOT NULL, 
    destination VARCHAR(64) NOT NULL, 
    start_date DATE, 
    days INTEGER DEFAULT '1' NOT NULL, 
    people INTEGER DEFAULT '2' NOT NULL, 
    budget_tier VARCHAR(16) DEFAULT 'comfort' NOT NULL, 
    status VARCHAR(16) DEFAULT 'draft' NOT NULL, 
    prefs JSONB DEFAULT '{}'::jsonb NOT NULL, 
    card JSONB DEFAULT '{}'::jsonb NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE SET NULL, 
    FOREIGN KEY(conversation_id) REFERENCES conversations (id) ON DELETE SET NULL
);

CREATE INDEX ix_trips_user_id ON trips (user_id);

CREATE INDEX ix_trips_destination ON trips (destination);

CREATE TABLE trip_days (
    id UUID NOT NULL, 
    trip_id UUID NOT NULL, 
    day_index INTEGER NOT NULL, 
    label VARCHAR(16) NOT NULL, 
    date_label VARCHAR(32), 
    weather JSONB, 
    items JSONB DEFAULT '[]'::jsonb NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(trip_id) REFERENCES trips (id) ON DELETE CASCADE
);

CREATE INDEX ix_trip_days_trip_id ON trip_days (trip_id);

INSERT INTO alembic_version (version_num) VALUES ('0001_init') RETURNING alembic_version.version_num;

COMMIT;


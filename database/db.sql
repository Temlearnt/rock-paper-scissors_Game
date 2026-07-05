-- WARNING: This schema is for context only and is not meant to be run.
-- Table order and constraints may not be valid for execution.

CREATE TABLE public.rooms (
  id uuid NOT NULL DEFAULT gen_random_uuid(),
  room_code character varying NOT NULL UNIQUE,
  host_id uuid,
  status character varying DEFAULT 'waiting'::character varying,
  max_players integer DEFAULT 4,
  current_players integer DEFAULT 1,
  created_at timestamp without time zone DEFAULT now(),
  updated_at timestamp without time zone DEFAULT now(),
  game_type character varying DEFAULT 'rps'::character varying,
  CONSTRAINT rooms_pkey PRIMARY KEY (id)
);
CREATE TABLE public.players (
  id uuid NOT NULL DEFAULT gen_random_uuid(),
  room_id uuid,
  user_id uuid,
  player_name character varying,
  score integer DEFAULT 0,
  is_ready boolean DEFAULT false,
  joined_at timestamp without time zone DEFAULT now(),
  avatar_url text,
  total_games integer DEFAULT 0,
  wins integer DEFAULT 0,
  CONSTRAINT players_pkey PRIMARY KEY (id),
  CONSTRAINT players_room_id_fkey FOREIGN KEY (room_id) REFERENCES public.rooms(id)
);
CREATE TABLE public.leaderboard (
  id uuid NOT NULL DEFAULT gen_random_uuid(),
  user_id uuid,
  player_name character varying,
  score integer,
  game_mode character varying,
  created_at timestamp without time zone DEFAULT now(),
  wins integer DEFAULT 0,
  games_played integer DEFAULT 0,
  updated_at timestamp without time zone DEFAULT now(),
  CONSTRAINT leaderboard_pkey PRIMARY KEY (id)
);
CREATE TABLE public.game_sessions (
  id uuid NOT NULL DEFAULT gen_random_uuid(),
  room_id uuid,
  game_state jsonb DEFAULT '{}'::jsonb,
  current_turn uuid,
  round_number integer DEFAULT 1,
  max_rounds integer DEFAULT 5,
  status character varying DEFAULT 'waiting'::character varying,
  winner_id uuid,
  created_at timestamp without time zone DEFAULT now(),
  updated_at timestamp without time zone DEFAULT now(),
  game_type character varying DEFAULT 'rps'::character varying,
  started_at timestamp without time zone,
  finished_at timestamp without time zone,
  CONSTRAINT game_sessions_pkey PRIMARY KEY (id),
  CONSTRAINT game_sessions_room_id_fkey FOREIGN KEY (room_id) REFERENCES public.rooms(id)
);
CREATE TABLE public.game_actions (
  id uuid NOT NULL DEFAULT gen_random_uuid(),
  game_session_id uuid,
  player_id uuid,
  action_type character varying,
  action_data jsonb,
  turn_number integer,
  created_at timestamp without time zone DEFAULT now(),
  image_data text,
  confidence double precision,
  detection_data jsonb,
  CONSTRAINT game_actions_pkey PRIMARY KEY (id),
  CONSTRAINT game_actions_game_session_id_fkey FOREIGN KEY (game_session_id) REFERENCES public.game_sessions(id),
  CONSTRAINT game_actions_player_id_fkey FOREIGN KEY (player_id) REFERENCES public.players(id)
);
CREATE TABLE public.detection_logs (
  id uuid NOT NULL DEFAULT gen_random_uuid(),
  game_session_id uuid,
  player_id uuid,
  predicted_class character varying,
  confidence double precision,
  probabilities jsonb,
  image_url text,
  model_version character varying,
  created_at timestamp without time zone DEFAULT now(),
  CONSTRAINT detection_logs_pkey PRIMARY KEY (id),
  CONSTRAINT detection_logs_game_session_id_fkey FOREIGN KEY (game_session_id) REFERENCES public.game_sessions(id),
  CONSTRAINT detection_logs_player_id_fkey FOREIGN KEY (player_id) REFERENCES public.players(id)
);
CREATE TABLE public.room_history (
  id uuid NOT NULL DEFAULT gen_random_uuid(),
  room_id uuid,
  game_session_id uuid,
  winner_id uuid,
  total_rounds integer,
  duration_seconds integer,
  created_at timestamp without time zone DEFAULT now(),
  CONSTRAINT room_history_pkey PRIMARY KEY (id),
  CONSTRAINT room_history_room_id_fkey FOREIGN KEY (room_id) REFERENCES public.rooms(id),
  CONSTRAINT room_history_game_session_id_fkey FOREIGN KEY (game_session_id) REFERENCES public.game_sessions(id)
);
from flask import Flask, request, redirect, jsonify, json
import time
import threading
from collections import OrderedDict
import jiosaavn
import os
from traceback import print_exc
from flask_cors import CORS

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET", 'thankyoutonystark#weloveyou3000')
CORS(app)


@app.route('/')
def home():
    return redirect("https://cyberboysumanjay.github.io/JioSaavnAPI/")


@app.route('/song/')
def search():
    lyrics = False
    songdata = True
    query = request.args.get('query')
    lyrics_ = request.args.get('lyrics')
    songdata_ = request.args.get('songdata')
    if lyrics_ and lyrics_.lower() != 'false':
        lyrics = True
    if songdata_ and songdata_.lower() != 'true':
        songdata = False
    if query:
        return jsonify(jiosaavn.search_for_song(query, lyrics, songdata))
    else:
        error = {
            "status": False,
            "error": 'Query is required to search songs!'
        }
        return jsonify(error)


@app.route('/song/get/')
def get_song():
    lyrics = False
    id = request.args.get('id')
    lyrics_ = request.args.get('lyrics')
    if lyrics_ and lyrics_.lower() != 'false':
        lyrics = True
    if id:
        resp = jiosaavn.get_song(id, lyrics)
        if not resp:
            error = {
                "status": False,
                "error": 'Invalid Song ID received!'
            }
            return jsonify(error)
        else:
            return jsonify(resp)
    else:
        error = {
            "status": False,
            "error": 'Song ID is required to get a song!'
        }
        return jsonify(error)


@app.route('/playlist/')
def playlist():
    lyrics = False
    query = request.args.get('query')
    lyrics_ = request.args.get('lyrics')
    if lyrics_ and lyrics_.lower() != 'false':
        lyrics = True
    if query:
        id = jiosaavn.get_playlist_id(query)
        songs = jiosaavn.get_playlist(id, lyrics)
        return jsonify(songs)
    else:
        error = {
            "status": False,
            "error": 'Query is required to search playlists!'
        }
        return jsonify(error)


@app.route('/album/')
def album():
    lyrics = False
    query = request.args.get('query')
    lyrics_ = request.args.get('lyrics')
    if lyrics_ and lyrics_.lower() != 'false':
        lyrics = True
    if query:
        id = jiosaavn.get_album_id(query)
        songs = jiosaavn.get_album(id, lyrics)
        return jsonify(songs)
    else:
        error = {
            "status": False,
            "error": 'Query is required to search albums!'
        }
        return jsonify(error)


@app.route('/lyrics/')
def lyrics():
    query = request.args.get('query')

    if query:
        try:
            if 'http' in query and 'saavn' in query:
                id = jiosaavn.get_song_id(query)
                lyrics = jiosaavn.get_lyrics(id)
            else:
                lyrics = jiosaavn.get_lyrics(query)
            response = {}
            response['status'] = True
            response['lyrics'] = lyrics
            return jsonify(response)
        except Exception as e:
            error = {
                "status": False,
                "error": str(e)
            }
            return jsonify(error)

    else:
        error = {
            "status": False,
            "error": 'Query containing song link or id is required to fetch lyrics!'
        }
        return jsonify(error)


@app.route('/result/')
def result():
    lyrics = False
    query = request.args.get('query')
    lyrics_ = request.args.get('lyrics')
    if lyrics_ and lyrics_.lower() != 'false':
        lyrics = True

    if 'saavn' not in query:
        return jsonify(jiosaavn.search_for_song(query, lyrics, True))
    try:
        if '/song/' in query:
            print("Song")
            song_id = jiosaavn.get_song_id(query)
            song = jiosaavn.get_song(song_id, lyrics)
            return jsonify(song)

        elif '/album/' in query:
            print("Album")
            id = jiosaavn.get_album_id(query)
            songs = jiosaavn.get_album(id, lyrics)
            return jsonify(songs)

        elif '/playlist/' or '/featured/' in query:
            print("Playlist")
            id = jiosaavn.get_playlist_id(query)
            songs = jiosaavn.get_playlist(id, lyrics)
            return jsonify(songs)

    except Exception as e:
        print_exc()
        error = {
            "status": True,
            "error": str(e)
        }
        return jsonify(error)
    return None


def _to_saavn_song(song):
    if not song:
        return None
    media_url = song.get('media_url', '')
    download_urls = []
    if media_url:
        if '_320.mp4' in media_url:
            download_urls.append({'quality': '96kbps', 'url': media_url.replace('_320.mp4', '_96.mp4')})
            download_urls.append({'quality': '160kbps', 'url': media_url.replace('_320.mp4', '_160.mp4')})
            download_urls.append({'quality': '320kbps', 'url': media_url})
        elif '_160.mp4' in media_url:
            download_urls.append({'quality': '96kbps', 'url': media_url.replace('_160.mp4', '_96.mp4')})
            download_urls.append({'quality': '160kbps', 'url': media_url})
        else:
            download_urls.append({'quality': '320kbps', 'url': media_url})

    primary_raw = song.get('primary_artists', '')
    primary_artists = [
        {'id': '', 'name': name.strip()}
        for name in primary_raw.split(',')
        if name.strip()
    ]
    duration_raw = song.get('duration')
    try:
        duration = int(duration_raw) if duration_raw is not None else None
    except (ValueError, TypeError):
        duration = None

    image_url = song.get('image', '')
    images = [{'quality': '500x500', 'url': image_url}] if image_url else []

    return {
        'id': str(song.get('id', '')),
        'name': song.get('song', ''),
        'duration': duration,
        'explicitContent': str(song.get('explicit_content', '0')) in ('1', 'true', 'True'),
        'artists': {
            'primary': primary_artists,
            'featured': [],
            'all': primary_artists,
        },
        'image': images,
        'downloadUrl': download_urls,
        'album': {
            'id': song.get('albumid'),
            'name': song.get('album'),
        },
    }


_CACHE_LOCK = threading.Lock()
_CACHE = OrderedDict()
_CACHE_TTL = 600  # 10 minutes
_CACHE_MAX = 5000


def _cache_get(key):
    now = time.time()
    with _CACHE_LOCK:
        entry = _CACHE.get(key)
        if not entry:
            return None
        ts, val = entry
        if now - ts > _CACHE_TTL:
            _CACHE.pop(key, None)
            return None
        _CACHE.move_to_end(key)
        return val


def _cache_set(key, val):
    with _CACHE_LOCK:
        _CACHE[key] = (time.time(), val)
        _CACHE.move_to_end(key)
        while len(_CACHE) > _CACHE_MAX:
            _CACHE.popitem(last=False)


@app.route('/health')
def health():
    return jsonify({'status': 'ok'})


@app.route('/api/search/songs')
def api_search_songs():
    query = request.args.get('query', '').strip()
    limit = request.args.get('limit', default=5, type=int)
    if not query:
        return jsonify({'success': False, 'data': {'total': 0, 'results': []}}), 400
    cache_key = f'search:{query.lower()}:{limit}'
    cached = _cache_get(cache_key)
    if cached is not None:
        return jsonify(cached)
    raw_songs = jiosaavn.search_for_song(query, False, True, limit=limit) or []
    if isinstance(raw_songs, dict):
        raw_songs = [raw_songs]
    results = [s for s in (_to_saavn_song(item) for item in raw_songs[:limit]) if s]
    payload = {
        'success': True,
        'data': {
            'total': len(results),
            'results': results,
        },
    }
    _cache_set(cache_key, payload)
    return jsonify(payload)


@app.route('/api/songs/<song_id>')
def api_get_song(song_id):
    cache_key = f'song:{song_id}'
    cached = _cache_get(cache_key)
    if cached is not None:
        return jsonify(cached)
    song = jiosaavn.get_song(song_id, False)
    formatted = _to_saavn_song(song)
    if not formatted:
        return jsonify({'success': False, 'data': []}), 404
    payload = {
        'success': True,
        'data': [formatted],
    }
    _cache_set(cache_key, payload)
    return jsonify(payload)


if __name__ == '__main__':
    app.debug = True
    app.run(host='0.0.0.0', port=5100, use_reloader=True, threaded=True)

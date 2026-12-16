import os
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import StreamingResponse
import requests
import yt_dlp

app = FastAPI(title="YouTube Direct Stream API")

PROXIES = [
    "http://fxqi6j3t:fXqI6j3T@103.170.254.12:49447",
    "http://xnqy0n3r:xNQY0n3r@103.183.118.118:31374",
    "http://g2rTXpNfPdcw2fzGtWKp62yH:nizar1elad2@fr-par.pvdata.host:8080",
    "http://g2rTXpNfPdcw2fzGtWKp62yH:nizar1elad2@ae-dub.pvdata.host:8080",
    "http://g2rTXpNfPdcw2fzGtWKp62yH:nizar1elad2@za-joh.pvdata.host:8080",
    "http://506061324:enya07141013@authproxy.fju.edu.tw:3128",
]

BASE_YDL_OPTS = {
    "format": "best[vcodec!=none][acodec!=none]/best",
    "js_runtimes": {
        "node": {}
    },
    "extractor_args": {
        "youtube": {
            "player_client": ["tv_samsung"],
            "skip": ["web", "web_safari"],
        }
    },
    "socket_timeout": 15,
    "quiet": True,
    "no_warnings": True,
}

cookie_file = os.getenv("YTDLP_COOKIE_FILE", "cookies.txt")
if os.path.exists(cookie_file):
    BASE_YDL_OPTS["cookiefile"] = cookie_file


def extract_url_with_fallback(video_id: str) -> tuple[str, str]:
    """Try each proxy in order and return (direct_stream_url, proxy_used)."""
    video_url = f"https://www.youtube.com/watch?v={video_id}"
    errors: list[str] = []

    for proxy in PROXIES:
        ydl_opts = {**BASE_YDL_OPTS, "proxy": proxy}
        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(video_url, download=False)
                stream_url = info.get("url")
                if stream_url:
                    return stream_url, proxy
                errors.append(f"{proxy.split('@')[-1]}: no stream URL")
        except Exception as e:
            short_err = str(e).splitlines()[0] if str(e) else type(e).__name__
            errors.append(f"{proxy.split('@')[-1]}: {short_err[:90]}")

    raise HTTPException(
        status_code=500,
        detail=f"Extraction failed across all proxies: {' | '.join(errors[-3:])}",
    )


@app.get("/get-url")
async def get_direct_url(id: str = Query(..., description="The YouTube Video ID")):
    """Returns the raw stream URL extracted via the first working proxy."""
    url, proxy_used = extract_url_with_fallback(id)
    return {
        "video_id": id,
        "direct_url": url,
        "proxy_host": proxy_used.split("@")[-1],
    }


@app.get("/stream")
async def stream_video(id: str = Query(..., description="The YouTube Video ID")):
    """Proxies the video stream binary data through the same proxy used for extraction."""
    real_url, proxy_used = extract_url_with_fallback(id)

    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"
    }
    request_proxies = {"http": proxy_used, "https": proxy_used}

    try:
        yt_response = requests.get(
            real_url,
            headers=headers,
            proxies=request_proxies,
            stream=True,
            timeout=(5, 30),
        )
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Stream request failed: {str(e)}")

    if yt_response.status_code != 200:
        yt_response.close()
        raise HTTPException(
            status_code=yt_response.status_code,
            detail="YouTube rejected stream proxy request",
        )

    def chunk_generator():
        try:
            for chunk in yt_response.iter_content(chunk_size=1024 * 64):
                if chunk:
                    yield chunk
        finally:
            yt_response.close()

    return StreamingResponse(
        chunk_generator(),
        media_type="video/mp4",
        headers={"Content-Disposition": f'inline; filename="{id}.mp4"'},
    )


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)

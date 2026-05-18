import os
import re
from urllib.parse import quote

import requests


class SteamGridDBService:

    REQUEST_TIMEOUT = 30
    BASE_URL = "https://www.steamgriddb.com/api/v2"
    IMAGE_HEADERS = {
        "User-Agent": "MS-Play-Room/1.0",
        "Referer": "https://www.steamgriddb.com/",
    }

    def __init__(self, api_key: str):
        if not api_key:
            raise ValueError("STEAMGRIDDB_API_KEY não definida")

        self.api_key = api_key
        self.headers = {
            "Authorization": f"Bearer {api_key}",
        }

    def _get(self, url: str) -> requests.Response | None:
        try:
            return requests.get(
                url,
                headers=self.headers,
                timeout=self.REQUEST_TIMEOUT,
            )
        except requests.RequestException as exc:
            print(f"Erro request SteamGridDB: {exc}")
            return None

    def _parse_json(self, response: requests.Response) -> dict | list | None:
        try:
            return response.json()
        except ValueError:
            print("Resposta inválida SteamGridDB:", response.text[:200])
            return None

    def _download_image(self, image_url: str) -> bytes | None:
        try:
            response = requests.get(
                image_url,
                headers=self.IMAGE_HEADERS,
                timeout=self.REQUEST_TIMEOUT,
            )
            if response.status_code != 200:
                return None
            return response.content
        except requests.RequestException as exc:
            print(f"Erro ao baixar imagem: {exc}")
            return None

    def _search_variants(self, nome: str) -> list[str]:
        base = nome.strip()
        if not base:
            return []

        cleaned = re.sub(
            r"\s+",
            " ",
            re.sub(r"[^\w\s\-:!'()]", " ", base, flags=re.UNICODE),
        ).strip()

        variants = [
            base,
            cleaned,
            base.title(),
            cleaned.title(),
        ]

        seen = set()
        unique = []
        for item in variants:
            key = item.casefold()
            if key and key not in seen:
                seen.add(key)
                unique.append(item)
        return unique

    def _score_match(self, query: str, candidate: dict) -> int:
        q = query.casefold()
        name = candidate.get("name", "").casefold()
        if not name:
            return 0

        score = 0
        if q == name:
            score += 100
        if q in name or name in q:
            score += 40

        q_words = set(re.findall(r"\w+", q))
        n_words = set(re.findall(r"\w+", name))
        score += len(q_words & n_words) * 12

        for token in ("remake", "definitive", "edition", "deluxe", "ultimate"):
            if token in q and token in name:
                score += 15

        if candidate.get("verified"):
            score += 3

        return score

    def _pick_best_match(self, query: str, results: list[dict]) -> dict | None:
        if not results:
            return None
        return max(results, key=lambda item: self._score_match(query, item))

    def _search_autocomplete(self, term: str) -> list[dict]:
        url = f"{self.BASE_URL}/search/autocomplete/{quote(term)}"
        response = self._get(url)
        if response is None or response.status_code != 200:
            if response is not None:
                print("Erro autocomplete:", response.status_code, response.text[:200])
            return []

        payload = self._parse_json(response)
        if not isinstance(payload, dict):
            return []
        return payload.get("data") or []

    def _search_games(self, term: str) -> list[dict]:
        url = f"{self.BASE_URL}/search/games/{quote(term)}"
        response = self._get(url)
        if response is None or response.status_code != 200:
            return []

        payload = self._parse_json(response)
        if not isinstance(payload, dict):
            return []
        return payload.get("data") or []

    def buscar_jogo(self, nome: str) -> dict | None:
        if not nome or not nome.strip():
            return None

        best = None
        best_score = -1

        for term in self._search_variants(nome):
            for results in (
                self._search_autocomplete(term),
                self._search_games(term),
            ):
                if not results:
                    continue
                candidate = self._pick_best_match(nome, results)
                if not candidate:
                    continue
                score = self._score_match(nome, candidate)
                if score > best_score:
                    best_score = score
                    best = candidate

            if best_score >= 40:
                break

        if not best:
            print(f"Nenhum jogo encontrado no SteamGridDB para: {nome}")
        return best

    def _first_asset_url(self, game_id: int | str, endpoints: list[str]) -> str | None:
        for endpoint in endpoints:
            url = f"{self.BASE_URL}/{endpoint}/game/{game_id}?limit=50"
            response = self._get(url)
            if response is None or response.status_code != 200:
                continue

            payload = self._parse_json(response)
            if not isinstance(payload, dict):
                continue

            items = payload.get("data") or []
            if not items:
                continue

            items = sorted(
                items,
                key=lambda item: item.get("score", 0),
                reverse=True,
            )
            image_url = items[0].get("url")
            if image_url:
                return image_url

        return None

    def baixar_capa(self, game_id: int | str) -> str | None:
        os.makedirs("assets/covers", exist_ok=True)

        image_url = self._first_asset_url(game_id, ["grids"])
        if not image_url:
            print(f"Nenhuma capa encontrada para o jogo {game_id}")
            return None

        image_data = self._download_image(image_url)
        if not image_data:
            return None

        save_path = f"assets/covers/{game_id}.png"
        with open(save_path, "wb") as f:
            f.write(image_data)

        return save_path

    def baixar_fundo(self, game_id: int | str) -> str | None:
        os.makedirs("assets/backgrounds", exist_ok=True)

        image_url = self._first_asset_url(game_id, ["heroes", "backgrounds"])
        if not image_url:
            print(f"Nenhum fundo encontrado para o jogo {game_id}")
            return None

        image_data = self._download_image(image_url)
        if not image_data:
            return None

        save_path = f"assets/backgrounds/{game_id}_bg.png"
        with open(save_path, "wb") as f:
            f.write(image_data)

        return save_path

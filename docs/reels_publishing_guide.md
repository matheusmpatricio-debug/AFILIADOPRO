# Publicação automática de Reels — o que precisa

> Documento de verificação para **T7 (Reels automatizados)**.
> NÃO implementado ainda. Requisitos e limites abaixo; falta edição de vídeo e aprovação da API.

## 1. Requisitos da conta

- Conta **Instagram Business** (não Personal/Creator) para publicar via API;
- A aplicação precisa de `instagram_business_basic` (acesso básico à conta);
- O `META_ACCESS_TOKEN` (long-lived) deve estar no `.env`.
- O app precisa passar pela **App Review** para permissões publicadas (ou ter acesso avançado).

## 2. Fluxo da Graph API

1. **Criar container de mídia:**
   ```http
   POST https://graph.instagram.com/v27.0/{ig-id}/media
   ?media_type=REELS
   &video_url=https://seuhost/publico/video.mp4
   &caption=Legenda
   &share_to_feed=true
   &access_token={token}
   ```
   Resposta: `{ "id": "<IG_CONTAINER_ID>" }`.
2. **Polling de status:**
   ```http
   GET https://graph.instagram.com/v27.0/{container-id}?fields=status_code
   ```
   Esperar `status_code=FINISHED` (verificar cerca de 1x/minuto, até ~5 min).
3. **Publicar:**
   ```http
   POST https://graph.instagram.com/v27.0/{ig-id}/media_publish
   ?creation_id={container-id}
   &access_token={token}
   ```

## 3. Especificações do vídeo

| Item | Requisito |
|---|---|
| Container | MP4 ou MOV, sem edit lists, `moov` no início do arquivo |
| Codec de vídeo | H.264 ou HEVC, scan progressivo, closed GOP, 4:2:0 |
| Codec de áudio | AAC, 48 kHz, mono ou stereo, 128 kbps |
| Framerate | 23–60 fps |
| Resolução | Máx. 1920 colunas; proporção **9:16 recomendada** |
| Bitrate vídeo | ≤ 25 Mbps (VBR) |
| Duração | **3 s até 15 min** |
| Tamanho | ≤ 300 MB |

## 4. Limites

- **25 publicações de Reels por 24h** (móvel) / 30 (API-published);
- **400 containers por 24h** (móvel);
- Container expira em **24h** se não publicado.

## 5. O que falta abaixo do código

- Equipamento/soft de **edição de vídeo** (ex.: FFmpeg, CapCut, Premiere);
- Criação de **legenda automática** (você já tem no `config/prompts`);
- **Hospedagem pública do vídeo** (Google Drive, Vimeo, S3, etc.) — não pode ser privado;
- Verificar as regras de **comunidade** do Instagram (evitar spoilers, clipes excessivos).

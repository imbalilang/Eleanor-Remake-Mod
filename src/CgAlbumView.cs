using System;
using System.Collections.Generic;
using TMPro;
using UnityEngine;
using UnityEngine.UI;

namespace EleanorRomance
{
    public static partial class EndingPageUI
    {
        // A read-only viewer. Only the story UI owns continuation actions and records CGs.
        private sealed class AlbumView
        {
            internal static readonly Color Ink = new Color32(23, 20, 32, 255);
            internal static readonly Color Gold = new Color32(240, 191, 98, 255);
            private static readonly Color Paper = new Color32(253, 239, 212, 255);
            private static readonly Color Muted = new Color32(177, 167, 184, 255);
            private static readonly Color Panel = new Color32(47, 41, 58, 255);
            private static readonly Color Rim = new Color32(86, 72, 89, 255);
            private readonly TMP_FontAsset font = ResolvePageFont();
            private readonly CgAlbum progress = CgAlbum.Shared;
            private readonly List<(Sprite Sprite, string Title)> available = new List<(Sprite, string)>();
            private Image background, grid, viewer, toolbar;
            private TextMeshProUGUI photoTitle;
            private int current;
            private bool saved;

            internal bool Visible => background != null && background.gameObject.activeInHierarchy;

            internal void Open(Transform host)
            {
                saved = progress.Sync();
                background = NewImage(host, "er_cg_album", Ink);
                Stretch(background.rectTransform);
                background.raycastTarget = true;
                ShowRoute(progress.FirstRoute);
            }

            internal void Close()
            {
                if (background == null) return;
                background.gameObject.SetActive(false);
                UnityEngine.Object.Destroy(background.gameObject);
            }

            // Work in a 1920 x 1080 design area even on a letterboxed or resized canvas.
            private Image Sheet(string name, Color color)
            {
                Image sheet = NewImage(background.transform, name, color);
                Stretch(sheet.rectTransform);
                var fit = sheet.gameObject.AddComponent<AspectRatioFitter>();
                fit.aspectRatio = 16f / 9f;
                fit.aspectMode = AspectRatioFitter.AspectMode.FitInParent;
                return sheet;
            }

            private static Image Box(Transform parent, string name, Color color, float x, float y,
                float width, float height, float areaWidth = 1920, float areaHeight = 1080)
            {
                Image image = NewImage(parent, name, color);
                image.raycastTarget = false;
                RectTransform rect = image.rectTransform;
                rect.anchorMin = new Vector2(x / areaWidth, 1 - (y + height) / areaHeight);
                rect.anchorMax = new Vector2((x + width) / areaWidth, 1 - y / areaHeight);
                rect.offsetMin = rect.offsetMax = Vector2.zero;
                return image;
            }

            internal static TextMeshProUGUI Label(Transform parent, string text, TMP_FontAsset font,
                float size, Color color, TextAlignmentOptions align = TextAlignmentOptions.Center)
            {
                var label = NewText(parent, "label", text, font, size, align, color);
                Stretch(label.rectTransform);
                label.enableAutoSizing = true;
                label.fontSizeMin = 10;
                label.fontSizeMax = size;
                label.enableWordWrapping = false;
                label.overflowMode = TextOverflowModes.Ellipsis;
                return label;
            }

            internal static void Click(Image face, Action action, bool tint = true)
            {
                face.raycastTarget = true;
                var button = face.gameObject.AddComponent<Button>();
                button.targetGraphic = face;
                button.navigation = new Navigation { mode = Navigation.Mode.None };
                if (tint)
                {
                    ColorBlock colors = button.colors;
                    colors.normalColor = face.color;
                    colors.highlightedColor = Color.Lerp(face.color, Color.white, 0.23f);
                    colors.pressedColor = Color.Lerp(face.color, Color.black, 0.18f);
                    colors.selectedColor = colors.normalColor;
                    colors.fadeDuration = 0.08f;
                    face.color = Color.white;
                    button.colors = colors;
                }
                else button.transition = Selectable.Transition.None;
                button.onClick.AddListener(() =>
                {
                    try { action(); }
                    catch (Exception ex)
                    {
                        CloseAlbum();
                        ModEntry.LogError("CG album view failed: " + ex);
                    }
                });
            }

            private void ShowRoute(CgAlbum.Route route)
            {
                if (grid != null)
                {
                    grid.gameObject.SetActive(false);
                    UnityEngine.Object.Destroy(grid.gameObject);
                }
                available.Clear();
                grid = Sheet("index", Ink);
                Transform page = grid.transform;
                Box(page, "top", Gold, 112, 76, 1696, 3);
                Box(page, "bottom", Rim, 112, 1001, 1696, 2);
                Box(page, "divider", Rim, 477, 108, 2, 862);
                var title = Box(page, "title", Color.clear, 112, 115, 322, 70);
                Label(title.transform, L.Get("er_album_title"), font, 44, Paper, TextAlignmentOptions.Left)
                    .fontStyle = FontStyles.Bold;
                int total = progress.CountAll;
                var counter = Box(page, "count", Color.clear, 112, 195, 322, 48);
                Label(counter.transform, L.Get("er_album_count") + "    " + total + " / " + CgAlbum.Total,
                    font, 26, Gold, TextAlignmentOptions.Left);
                Box(page, "track", Rim, 112, 263, 322, 6);
                if (total > 0) Box(page, "progress", Gold, 112, 263, 322f * total / CgAlbum.Total, 6);

                for (int i = 0; i < CgAlbum.Routes.Length; ++i)
                {
                    var tab = CgAlbum.Routes[i];
                    bool selected = route == tab;
                    var face = Box(page, "route", selected ? Gold : Panel, 112, 340 + 84 * i, 322, 70);
                    var name = Box(face.transform, "name", Color.clear, 19, 0, 198, 70, 322, 70);
                    Label(name.transform, L.Get(tab.Title), font, 27, selected ? Ink : Paper, TextAlignmentOptions.Left);
                    var number = Box(face.transform, "count", Color.clear, 222, 0, 81, 70, 322, 70);
                    Label(number.transform, progress.Count(tab) + " / " + tab.Photos.Length, font, 23,
                        selected ? Ink : Muted, TextAlignmentOptions.Right);
                    if (!selected) Click(face, () => ShowRoute(tab));
                }

                var hint = Box(page, "hint", Color.clear, 112, 712, 322, 138);
                var info = Label(hint.transform, L.Get(saved ? "er_album_hint" : "er_album_error"),
                    font, 23, saved ? Muted : Gold, TextAlignmentOptions.TopLeft);
                info.enableWordWrapping = true;
                var close = Box(page, "close", Panel, 112, 902, 322, 68);
                Label(close.transform, L.Get("er_album_close"), font, 26, Paper);
                Click(close, CloseAlbum);
                for (int i = 0; i < route.Photos.Length; ++i) Card(page, route.Photos[i], i, route.Photos.Length);
            }

            private void Card(Transform page, CgAlbum.Entry entry, int index, int routeCount)
            {
                var frames = progress.UnlockedFrames(entry);
                bool seen = frames.Length > 0;
                int photo = available.Count;
                Sprite sprite = null;
                string title = seen ? L.Get(entry.Title) : L.Get("er_album_locked");
                foreach (string key in frames)
                {
                    Sprite next = GetCgSprite(key);
                    if (next == null) continue;
                    if (sprite == null) sprite = next;
                    available.Add((next, title));
                }
                if (seen && sprite == null) title = L.Get("er_album_missing");
                else if (seen && entry.Frames.Length > 1) title += "    " + frames.Length + " / " + entry.Frames.Length;
                bool fourCol = routeCount > 9;
                int cols = fourCol ? 4 : 3;
                float cardW = fourCol ? 304f : 408f;
                float cardH = 270f;
                float stepX = fourCol ? 332f : 436f;
                float stepY = 296f;
                float artW = cardW - 8f;
                float artH = fourCol ? 166f : 225f;
                float footY = artH + 4f;
                float footH = cardH - footY;
                var card = Box(page, "slot_" + (index + 1), seen ? Rim : Panel,
                    528 + (index % cols) * stepX, 108 + (index / cols) * stepY, cardW, cardH);
                var art = Box(card.transform, "thumbnail", sprite == null ? Panel : Color.white,
                    4, 4, artW, artH, cardW, cardH);
                var number = Box(card.transform, "number", Color.clear, 10, footY, 44, footH, cardW, cardH);
                Label(number.transform, (index + 1).ToString("D2"), font, fourCol ? 19 : 21, seen ? Gold : Muted);
                var text = Box(card.transform, "caption", Color.clear, 58, footY, cardW - 66, footH, cardW, cardH);
                var caption = Label(text.transform, title, font, fourCol ? 20 : 23, seen ? Paper : Muted, TextAlignmentOptions.Left);
                if (fourCol) caption.enableWordWrapping = true;
                if (sprite == null)
                {
                    if (!seen)
                    {
                        float cx = artW * 0.5f;
                        float cy = artH * 0.5f;
                        // Pixel lock drawn with UI rectangles so it needs no emoji glyph.
                        Box(art.transform, "loop", Rim, cx - 16, cy - 27, 32, 27, artW, artH);
                        Box(art.transform, "hole", Panel, cx - 10, cy - 21, 20, 21, artW, artH);
                        Box(art.transform, "body", Rim, cx - 22, cy - 6, 44, 32, artW, artH);
                        Box(art.transform, "key", Panel, cx - 3, cy + 3, 6, 14, artW, artH);
                    }
                    return;
                }
                art.sprite = sprite;
                art.preserveAspect = true;
                Click(card, () => ShowPhoto(photo));
            }

            private void ShowPhoto(int index)
            {
                if (viewer == null)
                {
                    grid.gameObject.SetActive(false);
                    background.color = Color.black;
                    viewer = Sheet("photo", Color.white);
                    viewer.preserveAspect = true;
                    Click(viewer, () => toolbar.gameObject.SetActive(!toolbar.gameObject.activeSelf), false);
                    toolbar = Box(viewer.transform, "controls", new Color32(23, 20, 32, 235), 0, 978, 1920, 102);
                    toolbar.raycastTarget = true;
                    var title = Box(toolbar.transform, "title", Color.clear, 264, 12, 1060, 78, 1920, 102);
                    photoTitle = Label(title.transform, "", font, 29, Paper, TextAlignmentOptions.Left);
                    if (available.Count > 1)
                    {
                        PhotoButton("er_album_prev", 1360, () => ShowPhoto(current - 1));
                        PhotoButton("er_album_next", 1540, () => ShowPhoto(current + 1));
                    }
                    PhotoButton("er_album_back", 32, BackFromAlbum, true);
                    var hint = Box(toolbar.transform, "hint", Color.clear, 1720, 16, 180, 70, 1920, 102);
                    Label(hint.transform, L.Get("er_album_hide"), font, 20, Muted).enableWordWrapping = true;
                }
                current = (index + available.Count) % available.Count;
                var photo = available[current];
                viewer.sprite = photo.Sprite;
                photoTitle.text = (current + 1) + " / " + available.Count + "     " + photo.Title;
            }

            private void PhotoButton(string key, float x, Action action, bool back = false)
            {
                var face = Box(toolbar.transform, key, back ? Gold : Rim, x, 19, back ? 194 : 162, 64, 1920, 102);
                Label(face.transform, L.Get(key), font, 25, back ? Ink : Paper);
                Click(face, action);
            }

            internal bool BackToGrid()
            {
                if (viewer == null) return false;
                viewer.gameObject.SetActive(false);
                UnityEngine.Object.Destroy(viewer.gameObject);
                viewer = null;
                background.color = Ink;
                grid.gameObject.SetActive(true);
                return true;
            }
        }
    }
}

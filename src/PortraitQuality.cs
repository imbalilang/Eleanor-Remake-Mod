using System;
using System.Collections.Generic;
using System.Globalization;
using UnityEngine;

namespace EleanorRomance
{
    internal static class PortraitQuality
    {
        private enum Quality { Standard, HD, Auto }

        private const string HdPackId = "cute_portraits_hd"; // Steam Workshop 3842430578
        private const string Folder = "PortraitsHD/";
        private const int TextureWidth = 1470;
        private const int TextureHeight = 1070;
        private const int CacheLimit = 16;

        private sealed class Entry
        {
            internal string Key;
            internal Sprite Standard;
            internal float PixelsPerUnit;
            internal Vector2 Pivot;
            internal string BaseKey;
            internal RectInt Patch;
            internal Sprite Hd;
            internal long LastUsed;
            internal bool Unavailable;
        }

        private static readonly Dictionary<Sprite, Entry> Standards = new Dictionary<Sprite, Entry>();
        private static readonly Dictionary<Sprite, Entry> HdSprites = new Dictionary<Sprite, Entry>();
        private static LoadedMod indexedMod;
        private static ConfigEntry<string> setting;
        private static Quality quality;
        private static bool enabled;
        private static long clock;

        internal static void Enable()
        {
            enabled = true;
            try
            {
                if (setting == null)
                {
                    var config = ModHelper.GetConfig(ModConstants.ModId);
                    setting = config.Define(
                        "portrait_quality",
                        "Auto",
                        "立绘 / Portraits",
                        () => L.Get("er_config_portrait_quality"),
                        new[] { "Auto", "低清晰度", "高清晰度" },
                        () => L.Get("er_config_portrait_quality_tip") + "\n"
                            + L.Get("er_config_portrait_quality_warning"));
                    setting.OnChanged += OnQualityChanged;
                }
                quality = Resolve(ParseQuality(setting.Value));
            }
            catch (Exception ex)
            {
                StoryDirector.LogError("Portrait quality config unavailable: " + ex);
            }
        }

        private static Quality ParseQuality(string value)
        {
            switch ((value ?? "").Trim())
            {
                case "高清晰度":
                case "High":
                case "HD":
                    return Quality.HD;
                case "低清晰度":
                case "Low":
                case "Standard":
                    return Quality.Standard;
                default:
                    return Quality.Auto;
            }
        }

        private static Quality Resolve(Quality value)
        {
            if (value != Quality.Auto) return value;
            // The loader knows the selected mods before it runs their OnEnable callbacks.
            return ModLoader.IsModEnabled(HdPackId) ? Quality.HD : Quality.Standard;
        }

        private static void OnQualityChanged(string value)
        {
            quality = Resolve(ParseQuality(value));
            if (!enabled) return;
            RefreshVisible();
            if (quality == Quality.Standard) Clear();
        }

        internal static void Disable()
        {
            enabled = false;
            if (HdSprites.Count > 0) RefreshVisible();
            Clear();
        }

        internal static Sprite Standard(Sprite sprite)
        {
            return sprite != null && HdSprites.TryGetValue(sprite, out Entry entry)
                ? entry.Standard : sprite;
        }

        internal static bool Owns(Sprite sprite)
        {
            return sprite != null && HdSprites.ContainsKey(sprite);
        }

        // Choose by sprite ownership so an alias or an external mod using our key
        // can never promote a foreign sprite to this mod's artwork.
        internal static Sprite Select(Sprite sprite, LoadedMod mod = null)
        {
            if (sprite == null) return sprite;
            if (!enabled || quality != Quality.HD) return Standard(sprite);
            if (HdSprites.TryGetValue(sprite, out Entry ready))
            {
                ready.LastUsed = ++clock;
                return sprite;
            }
            mod = mod ?? PortraitCompat.FindOurMod();
            if (mod?.Sprites == null || mod.Sprites.Count == 0) return sprite;
            if (!ReferenceEquals(mod, indexedMod)) ReadIndex(mod);
            if (!Standards.TryGetValue(sprite, out Entry entry) || entry.Unavailable) return sprite;
            if (entry.Hd == null) Load(entry);
            if (entry.Hd == null) return sprite;
            entry.LastUsed = ++clock;
            return entry.Hd;
        }

        private static void ReadIndex(LoadedMod mod)
        {
            if (indexedMod != null) Clear();
            indexedMod = mod;
            try
            {
                string index = ModHelper.ReadModFileText(ModConstants.ModId, Folder + "index.csv");
                if (string.IsNullOrWhiteSpace(index))
                {
                    StoryDirector.LogError("HD portrait index unavailable.");
                    return;
                }
                int skipped = 0;
                foreach (string line in index.Split('\n'))
                {
                    string text = line.Trim();
                    if (text.Length == 0 || text[0] == '#') continue;
                    string[] fields = text.Split(',');
                    if ((fields.Length != 4 && fields.Length != 9) || !IsPortraitKey(fields[0])
                        || !TryReadPatch(fields, out string baseKey, out RectInt patch)
                        || !TryNumber(fields[1], out float ppu) || ppu <= 0f
                        || !TryNumber(fields[2], out float x) || x < 0f || x > 1f
                        || !TryNumber(fields[3], out float y) || y < 0f || y > 1f
                        || !mod.Sprites.TryGetValue(fields[0], out Sprite standard) || standard == null)
                    {
                        skipped++;
                        continue;
                    }
                    Standards[standard] = new Entry
                    {
                        Key = fields[0], Standard = standard, PixelsPerUnit = ppu, Pivot = new Vector2(x, y),
                        BaseKey = baseKey, Patch = patch
                    };
                }
                if (skipped > 0) StoryDirector.LogError("Skipped HD portrait entries: " + skipped);
            }
            catch (Exception ex)
            {
                StoryDirector.LogError("HD portrait index could not be read: " + ex);
            }
        }

        private static bool IsPortraitKey(string key)
        {
            if (!key.StartsWith("cp_portrait_", StringComparison.Ordinal)
                && !key.StartsWith("er_portrait_", StringComparison.Ordinal)
                && !key.StartsWith("er_expr_", StringComparison.Ordinal)) return false;
            foreach (char c in key)
                if (c != '_' && (c < 'a' || c > 'z') && (c < '0' || c > '9')) return false;
            return true;
        }

        private static bool TryReadPatch(string[] fields, out string baseKey, out RectInt patch)
        {
            baseKey = null;
            patch = default;
            if (fields.Length == 4) return true;

            string parent = fields[4];
            if (!fields[0].StartsWith("er_expr_", StringComparison.Ordinal)
                || !IsPortraitKey(parent) || parent.StartsWith("er_expr_", StringComparison.Ordinal)
                || !int.TryParse(fields[5], NumberStyles.None, CultureInfo.InvariantCulture, out int x)
                || !int.TryParse(fields[6], NumberStyles.None, CultureInfo.InvariantCulture, out int y)
                || !int.TryParse(fields[7], NumberStyles.None, CultureInfo.InvariantCulture, out int width)
                || !int.TryParse(fields[8], NumberStyles.None, CultureInfo.InvariantCulture, out int height)
                || width <= 0 || height <= 0 || x > TextureWidth - width || y > TextureHeight - height)
                return false;

            baseKey = parent;
            patch = new RectInt(x, y, width, height);
            return true;
        }

        private static bool TryNumber(string value, out float result)
        {
            return float.TryParse(value, NumberStyles.Float, CultureInfo.InvariantCulture, out result)
                && !float.IsInfinity(result) && !float.IsNaN(result);
        }

        private static void Load(Entry entry)
        {
            Texture2D texture = null;
            try
            {
                texture = new Texture2D(2, 2, TextureFormat.RGBA32, false, false)
                {
                    name = entry.Key + " HD",
                    filterMode = FilterMode.Point,
                    wrapMode = TextureWrapMode.Clamp
                };
                ReadPng(texture, entry.BaseKey ?? entry.Key, TextureWidth, TextureHeight,
                    discardPixels: entry.BaseKey == null);
                if (entry.BaseKey != null) ApplyPatch(texture, entry);

                TrimCache();
                entry.Hd = Sprite.Create(texture, new Rect(0, 0, texture.width, texture.height),
                    entry.Pivot, entry.PixelsPerUnit, 0, SpriteMeshType.FullRect);
                if (entry.Hd == null) throw new InvalidOperationException("Could not create HD sprite");
                entry.Hd.name = entry.Key;
                HdSprites.Add(entry.Hd, entry);
            }
            catch (Exception ex)
            {
                entry.Unavailable = true;
                if (entry.Hd != null) UnityEngine.Object.Destroy(entry.Hd);
                entry.Hd = null;
                if (texture != null) UnityEngine.Object.Destroy(texture);
                StoryDirector.LogError("HD portrait fell back to Standard for " + entry.Key + ": " + ex.Message);
            }
        }

        private static void ReadPng(Texture2D texture, string key, int width, int height, bool discardPixels)
        {
            byte[] png = ModHelper.ReadModFileBytes(ModConstants.ModId, Folder + key + ".png");
            if (png == null || !ImageConversion.LoadImage(texture, png, discardPixels)
                || texture.width != width || texture.height != height)
                throw new InvalidOperationException("Missing or invalid HD PNG: " + key);
        }

        private static void ApplyPatch(Texture2D texture, Entry entry)
        {
            RectInt rect = entry.Patch;
            var detail = new Texture2D(2, 2, TextureFormat.RGBA32, false, false);
            try
            {
                ReadPng(detail, entry.Key, rect.width, rect.height, discardPixels: false);
                // The package records Unity's bottom-left origin; replace RGBA bytes as-is.
                texture.SetPixels32(rect.x, rect.y, rect.width, rect.height, detail.GetPixels32());
                texture.Apply(updateMipmaps: false, makeNoLongerReadable: true);
            }
            finally
            {
                UnityEngine.Object.Destroy(detail);
            }
        }

        private static void TrimCache()
        {
            if (HdSprites.Count < CacheLimit) return;
            StoreUIManager ui = StoreUIManager.Instance;
            Sprite main = StoreClientMono.Instance?.image?.sprite;
            Sprite first = ui?.secGameObject?.image?.sprite;
            Sprite second = ui?.secGameObject2?.image?.sprite;
            Entry oldest = null;
            foreach (Entry entry in HdSprites.Values)
            {
                if (entry.Hd == main || entry.Hd == first || entry.Hd == second) continue;
                if (oldest == null || entry.LastUsed < oldest.LastUsed) oldest = entry;
            }
            if (oldest == null) return;
            HdSprites.Remove(oldest.Hd);
            Destroy(oldest);
        }

        private static void RefreshVisible()
        {
            StoreUIManager ui = StoreUIManager.Instance;
            Refresh(StoreClientMono.Instance?.image);
            Refresh(ui?.secGameObject?.image);
            Refresh(ui?.secGameObject2?.image);
        }

        private static void Refresh(SpriteRenderer renderer)
        {
            if (renderer == null || renderer.sprite == null) return;
            Sprite selected = Select(renderer.sprite);
            if (selected != renderer.sprite) renderer.sprite = selected;
        }

        private static void Clear()
        {
            foreach (Entry entry in HdSprites.Values) Destroy(entry);
            HdSprites.Clear();
            Standards.Clear();
            indexedMod = null;
        }

        private static void Destroy(Entry entry)
        {
            if (entry.Hd == null) return;
            UnityEngine.Object.Destroy(entry.Hd.texture);
            UnityEngine.Object.Destroy(entry.Hd);
            entry.Hd = null;
        }
    }
}

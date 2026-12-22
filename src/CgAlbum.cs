using System;
using System.Collections.Generic;
using System.Linq;

namespace EleanorRomance
{
    // Slot order follows CG_CURRENT_PLAN. Save the sprite key, never the position or translated title.
    internal sealed class CgAlbum
    {
        internal sealed class Entry
        {
            internal readonly string Key, Title;
            internal readonly string[] Frames;
            internal Entry(string key, string title, params string[] additionalFrames)
            {
                Key = key;
                Title = title;
                Frames = new[] { key }.Concat(additionalFrames).ToArray();
            }
        }

        internal sealed class Route
        {
            internal readonly string Title;
            internal readonly Entry[] Photos;
            internal Route(string title, params Entry[] photos) { Title = title; Photos = photos; }
        }

        private static Entry Chapter(string id, params string[] additionalFrames) =>
            new Entry(ChapterVisits.Art[id], ChapterScripts.All.First(c => c.Id == id).Title, additionalFrames);

        internal static readonly Route[] Routes =
        {
            new Route("er_album_love",
                Chapter("love_night_book"),
                new Entry("er_event_love_water_cut_cg", "er_story_cg_love_water_cut_title"),
                Chapter("love_trade_wall"), Chapter("love_night_supper"), Chapter("love_day_promenade"),
                Chapter("love_trade_kiss"), Chapter("love_night_stay"), Chapter("love_night_bathhouse"),
                new Entry("er_ending_love_wedding", "er_ending_love_title")),
            new Route("er_album_maid",
                new Entry("er_event_maid_signature_cg", "er_cg_signature_title"),
                new Entry("er_event_maid_steps_cg", "er_cg_apron_title"),
                Chapter("maid_trade_shopkeeper"), Chapter("maid_stage_soundcheck"),
                Chapter("maid_night_steps", "er_event_maid_steps_cg_3", "er_event_maid_steps_cg_4"),
                Chapter("maid_trade_shutters"),
                // The original overhead shot keeps its saved key even though it now closes the scene.
                Chapter("maid_night_costume", "er_event_maid_costume_cg_3", "er_event_maid_costume_cg"),
                new Entry("er_event_maid_gala_cg", "er_story_cg_gala_title"),
                Chapter("maid_night_encore", "er_event_maid_encore_cg_2", "er_event_maid_encore_cg_3"),
                new Entry("er_ending_maid_cg", "er_ending_maid_title")),
            new Route("er_album_dual",
                Chapter("dual_trade_dice"),
                new Entry("er_event_harem_first_kiss_cg", "er_cg_dv08_title"),
                new Entry("er_event_harem_lydia_date_cg", "er_story_cg_date_title"),
                new Entry("er_event_harem_nod_cg", "er_cg_dv13_title"),
                Chapter("dual_night_bath"), Chapter("dual_trade_brooch"),
                Chapter("dual_night_fireworks"), Chapter("dual_night_hotel"),
                new Entry("er_ending_harem_shop_cg", "er_cg_shop_title")),
            new Route("er_album_rev",
                Chapter("rev_trade_sill"), Chapter("rev_trade_wrist"), Chapter("rev_ride"),
                new Entry("er_event_revolution_embrace_cg", "er_story_cg_revolution_embrace_title"),
                Chapter("rev_night_departure"),
                new Entry("er_ending_revolution_cg", "er_cg_reunion_title"),
                Chapter("rev_night_jacket"), Chapter("rev_night_barracks"),
                new Entry("er_ending_revolution_knock_cg", "er_cg_knock_title"))
        };

        private const string FileName = "cg_album.txt";
        internal static readonly CgAlbum Shared = new CgAlbum(
            () => ModHelper.ReadModDataFileText(ModConstants.ModId, FileName),
            data => ModHelper.WriteModDataFileText(ModConstants.ModId, FileName, data));

        internal static readonly int Total = Routes.Sum(route => route.Photos.Length);
        private readonly SortedSet<string> seen = new SortedSet<string>(StringComparer.Ordinal);
        private readonly Func<string> read;
        private readonly Action<string> write;
        private bool loaded, dirty;

        internal CgAlbum(Func<string> read, Action<string> write)
        {
            this.read = read;
            this.write = write;
        }

        internal bool Seen(Entry entry) => entry.Frames.Any(seen.Contains);
        internal string[] UnlockedFrames(Entry entry) => entry.Frames.Where(seen.Contains).ToArray();
        internal int Count(Route route) => route.Photos.Count(Seen);
        internal int CountAll => Routes.Sum(Count);
        internal Route FirstRoute => Routes.FirstOrDefault(r => Count(r) > 0) ?? Routes[0];

        // Opening the album retries a failed save. Never overwrite an unreadable file.
        // Retain keys from other versions without counting them as current photos.
        internal bool Sync(string shownKey = null)
        {
            if (!loaded)
            {
                try
                {
                    string stored = read();
                    if (stored != null)
                        seen.UnionWith(stored.Split(new[] { '\r', '\n' }, StringSplitOptions.RemoveEmptyEntries));
                    loaded = true;
                }
                catch (Exception ex) { ModEntry.LogError("CG album read failed: " + ex.Message); }
            }

            if (!string.IsNullOrEmpty(shownKey) && Routes.Any(r => r.Photos.Any(p => p.Frames.Contains(shownKey))))
                dirty |= seen.Add(shownKey);
            if (loaded && dirty)
            {
                try
                {
                    write(string.Join("\n", seen));
                    dirty = false;
                }
                catch (Exception ex) { ModEntry.LogError("CG album save failed: " + ex.Message); }
            }
            return loaded && !dirty;
        }
    }
}

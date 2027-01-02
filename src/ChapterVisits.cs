using System;
using System.Collections;
using System.Linq;
using System.Collections.Generic;
using HarmonyLib;
using UnityEngine;

namespace EleanorRomance
{
    internal sealed class CgChoice
    {
        internal readonly string Label;
        internal readonly string[] Reply;
        internal CgChoice(string label, string[] reply) { Label = label; Reply = reply; }
    }

    internal sealed class CgChapter
    {
        internal readonly string Id, Title, Caption, BedtimeCue;
        internal readonly string[] Intro, Sold, Unsold, AfterTrade, PostCg, PostMerge;
        internal readonly CgChoice[] PostChoices;
        internal CgChapter(string id, string title, string[] intro, string[] sold, string[] unsold, string caption,
            string bedtimeCue = null, string[] postCg = null, CgChoice[] postChoices = null, string[] postMerge = null,
            string[] afterTrade = null)
        {
            Id = id; Title = title; Intro = intro; Sold = sold; Unsold = unsold; AfterTrade = afterTrade; Caption = caption; BedtimeCue = bedtimeCue;
            PostCg = postCg; PostChoices = postChoices; PostMerge = postMerge;
        }
        internal bool ShowStill(Action next) => EndingPageUI.ShowChapterPage(Title, ChapterVisits.Art[Id], Caption, next);
    }

    internal static class ChapterVisits
    {
        private const string P = "er.cg.";
        private const string TradeClientPrefix = "er_story_cg_";
        private static int Day => DualState.Today;
        private static int Date => Day + StoryDirector.StoryOffset();
        private static int Get(string key) => ModHelper.GetModDataInt(ModConstants.ModId, P + key, -1);
        private static void Set(string key, int value) => ModHelper.SetModDataInt(ModConstants.ModId, P + key, value);
        internal static bool Active => LoveA2Closing.Enabled && RomanceState.StoryActive;
        internal static readonly Dictionary<string, string> Art = new Dictionary<string, string>
        {
            {"love_night_book", "er_event_love_book_cg"}, {"love_trade_wall", "er_event_love_wall_cg"},
            {"love_night_supper", "er_event_love_supper_cg"}, {"love_day_promenade", "er_event_love_promenade_cg"},
            {"love_night_stay", "er_event_love_wakeup_cg"}, {"love_trade_kiss", "er_event_love_heart_kiss_cg"},
            {"love_night_bathhouse", "er_event_love_bathhouse_cg"}, {"dual_trade_dice", "er_event_harem_dice_cg"},
            {"dual_night_bath", "er_event_harem_bath_cg"}, {"dual_trade_brooch", "er_event_harem_rivals_cg"},
            {"dual_night_pool", "er_event_harem_pool_cg"},
            {"dual_night_fireworks", "er_event_harem_fireworks_cg_2"}, {"dual_night_hotel", "er_event_harem_hotel_cg"},
            {"maid_stage_soundcheck", "er_event_maid_soundcheck_cg"}, {"maid_trade_shopkeeper", "er_event_maid_shopkeeper_cg"},
            {"maid_night_steps", "er_event_maid_steps_cg_2"}, {"maid_trade_shutters", "er_event_maid_shutters_cg"},
            {"maid_night_costume", "er_event_maid_costume_cg_2"}, {"maid_night_encore", "er_event_maid_encore_cg"},
            {"rev_trade_sill", "er_event_revolution_sill_cg"}, {"rev_ride", "er_event_revolution_ride_cg"},
            {"rev_trade_wrist", "er_event_revolution_wrist_cg"}, {"rev_night_departure", "er_event_revolution_departure_cg"},
            {"rev_night_jacket", "er_event_revolution_jacket_cg"}, {"rev_night_barracks", "er_event_revolution_barracks_cg"}
        };
        private static (string Lead, string Companion) PortraitsFor(string id) => id switch
        {
            "love_night_book" or "love_trade_wall" or "love_night_supper" or "love_day_promenade"
                or "love_trade_kiss" => (ModConstants.EleanorIntimatePortrait, null),
            "love_night_bathhouse" => (ModConstants.EleanorIntimatePortrait, ModConstants.MotherHomePortraitBeauty),
            "dual_trade_dice" or "dual_night_pool" or "dual_night_hotel" => (ModConstants.EleanorPlainCasualPortrait, ModConstants.LydiaPortraitBeauty),
            "dual_final_shop" => ("eleanor1", ModConstants.LydiaPortraitBeauty),
            "dual_night_bath" => (ModConstants.LydiaPortraitBeauty, null),
            "dual_trade_brooch" => (ModConstants.EleanorBlackMeshPortrait, ModConstants.LydiaWhiteMeshPortrait),
            "dual_night_fireworks" => ("eleanor1", PortraitCompat.LydiaDateBeautyKey),
            "maid_stage_soundcheck" => (ModConstants.EleanorPlainCasualPortrait, null),
            "maid_trade_shopkeeper" => ("maleLower1", PortraitCompat.MaidKey),
            "maid_night_steps" or "maid_trade_shutters" or "maid_night_costume" => (PortraitCompat.MaidKey, null),
            "maid_night_encore" => (PortraitCompat.GalaKey, null),
            "rev_trade_sill" or "rev_trade_wrist" => ("eleanor_rev", null),
            "rev_ride" or "rev_night_jacket" => (ModConstants.EleanorLeatherPortrait, null),
            "rev_night_departure" or "rev_night_barracks" or "rev_final_second_knock" => (ModConstants.EleanorVestPortrait, null),
            _ => (ModConstants.EleanorPlainCasualPortrait, null)
        };
        private static string CompanionName(string companion)
        {
            if (string.IsNullOrEmpty(companion)) return null;
            if (companion == ModConstants.MotherHomePortraitBeauty) return L.Get("er_name_sophia");
            if (companion == ModConstants.LydiaPortraitBeauty
                || companion == ModConstants.LydiaWhiteMeshPortrait
                || companion == PortraitCompat.LydiaDateBeautyKey) return L.Get("er_name_lydia");
            if (companion == PortraitCompat.MaidKey) return L.Eleanor;
            return null;
        }
        private static bool Eligible(string id)
        {
            if (Get(id) >= 0) return false;
            bool love = LoveState.Started && !DualState.Active && !MaidState.Active;
            bool dual = DualState.Active && !ChapterFinales.ShopFinished && !DualState.Flag("ending_card_shown");
            bool pair = dual && DualState.Confirmed && DualDirector.RouteStoryFinished;
            bool maid = MaidState.Active && MaidV2State.CoWork && !MaidV2State.Ended;
            bool rev = RevolutionV2State.Enabled && !RomanceState.RevEndingShown && !ChapterFinales.KnockFinished;
            bool station = rev && !RevolutionV2State.Expedition && !RomanceState.RevComplete;
            int revReunion = ChapterFinales.ReunionDay;
            int dv13Day = DualState.SceneDay("dv13");
            switch (id)
            {
                // Route-phase gates only: delayed play must not lose a CG to an
                // absolute calendar window. Dates remain as old-save fallbacks.
                case "love_night_book": return love && LoveState.T1Done && !LoveState.Act1Done;
                case "love_trade_wall": return love && LoveState.A2T2Done && Get("love_night_supper") < 0 && !LoveState.Act3Done;
                case "love_night_supper": return love && LoveState.Act2Done && !LoveState.A3T3Done;
                case "love_day_promenade": return love && LoveState.A3T1Done && !LoveState.A3T2Done
                    && (Day > LoveState.LastImportantDay || LoveState.NextVisitDay <= Day + 1);
                case "love_night_stay": return love && LoveState.A3T3Done && LoveState.LastImportantDay == Day && !LoveState.Act3Done;
                case "love_trade_kiss": return love && LoveState.A3T2Done && !LoveState.Act3Done;
                case "love_night_bathhouse": return love && LoveState.A3T3Done && !LoveState.Act3Done
                    && (LoveState.LastImportantDay < 0 || Day >= LoveState.LastImportantDay + 2);
                case "dual_trade_dice": return dual && DualState.Done("dv01") && !DualState.Done("dv04");
                case "dual_night_bath": return pair && (dv13Day >= 0 ? Day >= dv13Day + 2 : Date >= 69);
                case "dual_trade_brooch": return pair && (dv13Day >= 0 ? Day >= dv13Day + 3 : Date >= 70);
                case "dual_night_pool": return pair && (dv13Day >= 0 ? Day >= dv13Day + 3 : Date >= 70);
                case "dual_night_fireworks": return pair && (dv13Day >= 0 ? Day >= dv13Day + 4 : Date >= 71);
                case "dual_night_hotel": return pair && (dv13Day >= 0 ? Day >= dv13Day + 5 : Date >= 72);
                case "maid_stage_soundcheck": return maid && MaidV2State.Act2Done;
                case "maid_trade_shopkeeper": return maid && MaidState.Progress >= 18;
                case "maid_night_steps": return maid && MaidV2State.Act3Done && Get("maid_stage_soundcheck") != Day;
                case "maid_trade_shutters": return maid && MaidV2State.Act2Done;
                case "maid_night_costume": return maid && MaidState.Progress >= 26
                    && (MaidState.ProgressDay < 0 || Day >= MaidState.ProgressDay + 1);
                case "maid_night_encore": return maid && MaidV2State.GalaInvited && MaidState.Progress == 27
                    && (MaidState.ProgressDay < 0 || Day >= MaidState.ProgressDay + 1);
                case "rev_trade_sill": return station && RevolutionV2State.Progress >= 283 && Get("rev_night_departure") < 0;
                case "rev_ride": return station && RevolutionV2State.Progress >= 284
                    && (RevolutionV2State.ProgressDay < 0 || Day >= RevolutionV2State.ProgressDay + 1);
                case "rev_trade_wrist": return station && RevolutionV2State.Progress >= 283 && Get("rev_night_departure") < 0;
                case "rev_night_departure": return station && RevolutionV2State.Progress == 286;
                case "rev_night_jacket": return rev && RomanceState.RevComplete
                    && (revReunion >= 0 ? Day >= revReunion + 2 : Date >= 73);
                case "rev_night_barracks": return rev && RomanceState.RevComplete
                    && (revReunion >= 0 ? Day >= revReunion + 3 : Date >= 74);
                default: return false;
            }
        }
        private static CgChapter Find(string id) => ChapterScripts.All.First(c => c.Id == id);

        internal static bool Bedtime(Action sleep)
        {
            if (!Active || Get("night") == Day) return false;
            // A proposal invitation expires tonight. Flexible visits can use their remaining nights.
            var c = Eligible("love_night_stay") ? Find("love_night_stay")
                : ChapterScripts.All.FirstOrDefault(x => x.BedtimeCue != null && Eligible(x.Id));
            if (c == null) return false;
            return PlayBedtime(c, sleep);
        }

        private static bool PlayBedtime(CgChapter c, Action sleep)
        {
            int day = Day;
            return WindowTalk(c.Id, ResolveLines(c.Intro), () =>
            {
                void Finish()
                {
                    Set(c.Id, day);
                    Set("night", day);
                    sleep();
                }
                if (c.Id == "love_night_stay")
                {
                    Set("wake", day + 1);
                    Finish();
                }
                else
                {
                    Action afterStill = HasPostCg(c)
                        ? () => { if (!StartCgStageTalk(c, Finish)) Finish(); }
                        : (Action)Finish;
                    if (!c.ShowStill(afterStill)) afterStill();
                }
            }, ResolveLine(c.BedtimeCue));
        }

        // Debug-panel shortcut: rebuild the minimum route state for one CG chapter
        // and start it through its normal entry (bedtime window talk, trade visit or
        // closing walk-in). Test shortcut only; it resets the mod's run state.
        internal static string DebugPlay(string id)
        {
            if (string.IsNullOrEmpty(id) || !Art.ContainsKey(id))
                return "未知 CG 章节：" + id;
            var ui = DialogUIManager.Instance;
            var store = PlayerStore.Instance;
            var manager = store?.storeClientManager;
            if (!RomanceState.StoryActive || ReferenceEquals(ui, null) || store == null || manager == null)
                return "当前不在可测试的经营场景。";
            if (Talking || EndingPageUI.PageOpen || store.currentClientInstance != null
                || store.isClientBeingArrested || store.isHandlingShootout
                || MaidGalaClosing.Active || LoveA2Closing.OwnsTonight || MaidGalaClosing.OwnsTonight)
                return "请先结束当前客人并关闭弹窗，再播放 CG 章节。";

            bool closing = id == "love_day_promenade" || id == "maid_stage_soundcheck";
            if (closing && store.storeState != PlayerStore.StoreState.OPEN)
                return "闭店 CG 章节需要先开门营业且柜台前没有客人。";
            string title = L.Get(Find(id).Title);
            DebugPrepareRoute(id);
            if (id.Contains("_trade_"))
            {
                manager.clientStack?.RemoveAll(IsChapterClient);
                var client = Trade(Find(id));
                if (client == null) return "CG 章节创建失败：《" + title + "》";
                manager.AddNextClient(client);
                if (store.storeState == PlayerStore.StoreState.OPEN)
                {
                    store.TryCallNextClient();
                    if (ReferenceEquals(store.currentClientInstance?.GetClientBlueprint(), client))
                        return "已启动 CG 章节《" + title + "》（" + id + "，营业交易；路线状态已重置）。";
                }
                return "已排队 CG 章节《" + title + "》（" + id + "，营业交易；开门后客人会出现）。";
            }
            if (closing)
            {
                if (!ClosingWalkIn(Find(id), null))
                    return "闭店 CG 章节《" + title + "》启动失败（请确认营业中且柜台前没有客人）。";
                return "已启动 CG 章节《" + title + "》（" + id + "，闭店来访；路线状态已重置）。";
            }
            if (!PlayBedtime(Find(id), () => { }))
                return "CG 章节《" + title + "》启动失败（请先结束当前对话）。";
            return "已启动 CG 章节《" + title + "》（" + id + "，睡前"
                + (id == "love_night_stay" ? "；唤醒页在次日早晨出现" : "") + "；路线状态已重置）。";
        }

        // Route fixtures for DebugPlay. Each resets the run state so the chapter
        // cannot be pre-empted by another route or a stale "already seen" flag.
        private static void DebugPrepareRoute(string id)
        {
            bool early = RomanceState.EarlyStart;
            RomanceState.ResetForNewGame(early);
            int day = Day;
            if (id.StartsWith("love_", StringComparison.Ordinal))
            {
                RomanceState.Route = 2;
                RomanceState.MotherState = 1;
                LoveState.Start(LoveState.Today);
                switch (id)
                {
                    case "love_night_book": LoveState.T1Done = true; break;
                    case "love_trade_wall": LoveState.A2T2Done = true; break;
                    case "love_night_supper": LoveState.Act2Done = true; break;
                    case "love_day_promenade": LoveState.A3T1Done = true; LoveState.NextVisitDay = day; break;
                    case "love_night_stay":
                        LoveState.A3T2Done = true;
                        LoveState.A3T3Done = true;
                        LoveState.LastImportantDay = day;
                        break;
                    case "love_trade_kiss": LoveState.A3T2Done = true; break;
                    case "love_night_bathhouse": LoveState.A3T3Done = true; LoveState.LastImportantDay = day - 2; break;
                }
                return;
            }
            if (id.StartsWith("dual_", StringComparison.Ordinal))
            {
                RomanceState.Route = 1;
                RomanceState.MotherState = 1;
                DualState.Accept();
                switch (id)
                {
                    case "dual_trade_dice": DualState.Flag("scene.dv01", true); break;
                    case "dual_night_bath": DebugDualPair(day - 2); break;
                    case "dual_trade_brooch": DebugDualPair(day - 3); break;
                    case "dual_night_pool": DebugDualPair(day - 3); break;
                    case "dual_night_fireworks": DebugDualPair(day - 4); break;
                    case "dual_night_hotel": DebugDualPair(day - 5); break;
                }
                return;
            }
            if (id.StartsWith("maid_", StringComparison.Ordinal))
            {
                RomanceState.Route = 2;
                RomanceState.MotherState = 1;
                RomanceState.ProtectionReady = true;
                RomanceState.DriveState = 4;
                MaidV2State.Enter();
                MaidState.Flag("v2.wilde_intro_done", true);
                switch (id)
                {
                    case "maid_stage_soundcheck": MaidV2State.Act2Done = true; break;
                    case "maid_trade_shopkeeper": MaidState.Progress = 18; break;
                    case "maid_night_steps": MaidV2State.Act2Done = true; MaidV2State.Act3Done = true; break;
                    case "maid_trade_shutters": MaidV2State.Act2Done = true; break;
                    case "maid_night_costume":
                        MaidState.Progress = 26;
                        MaidState.ProgressDay = day - 1;
                        break;
                    case "maid_night_encore":
                        MaidState.Progress = 27;
                        MaidState.ProgressDay = day - 1;
                        MaidV2State.GalaInvited = true;
                        break;
                }
                return;
            }
            if (id.StartsWith("rev_", StringComparison.Ordinal))
            {
                RomanceState.Route = 3;
                RomanceState.MotherState = 2;
                RomanceState.DriveState = 5;
                RomanceState.RevVersion = 2;
                switch (id)
                {
                    case "rev_trade_sill": RevolutionV2State.Progress = 283; break;
                    case "rev_ride": RevolutionV2State.Progress = 284; RevolutionV2State.ProgressDay = day - 1; break;
                    case "rev_trade_wrist": RevolutionV2State.Progress = 283; break;
                    case "rev_night_departure": RevolutionV2State.Progress = 286; break;
                    case "rev_night_jacket":
                        RevolutionV2State.Progress = 286;
                        RomanceState.RevComplete = true;
                        ModHelper.SetModDataInt(ModConstants.ModId, "revv2.cg.reunion_day", day - 2);
                        break;
                    case "rev_night_barracks":
                        RevolutionV2State.Progress = 286;
                        RomanceState.RevComplete = true;
                        ModHelper.SetModDataInt(ModConstants.ModId, "revv2.cg.reunion_day", day - 3);
                        break;
                }
            }
        }

        private static void DebugDualPair(int dv13Day)
        {
            DualState.Relation = 2;
            DualState.Flag("scene.dv13", true);
            DualState.SetSceneDay("dv13", dv13Day);
        }
        // Ignore stale end actions from a dialogue belonging to another day or loaded slot.
        private static object windowTicket;
        private static bool windowPortraitsShown;
        private static bool windowMonologueOwned;
        private static Dialogue closedWindowCue;
        private static StoreShutterButton raisedShutter;
        private static GameObject hiddenShutterBlocker;
        private static HashSet<Dialogue> windowNodes;
        private static bool closingSceneActive;
        internal static bool Talking => windowTicket != null;
        internal static bool ClosingSceneActive => closingSceneActive;
        internal static bool IsOwningDialogue(Dialogue dialogue) => Talking && dialogue != null && windowNodes != null && windowNodes.Contains(dialogue);
        internal static void ResetWindow()
        {
            windowTicket = null;
            windowNodes = null;
            closedWindowCue = null;
            closingSceneActive = false;
            if (windowMonologueOwned)
            {
                windowMonologueOwned = false;
                var ui = DialogUIManager.Instance;
                if (!ReferenceEquals(ui, null)) ui.isSecMonologuePlaying = false;
            }
            if (windowPortraitsShown) StoryPresentation.Clear();
            windowPortraitsShown = false;
            CgStageBackdrop.Hide();
            RestoreWindowShutter();
        }
        internal static bool CanAdvance(DialogUIManager ui)
        {
            if (ReferenceEquals(ui, null) || !IsOwningDialogue(ui.currentDialog)) return true;
            if (!ui.isSecMonologuePlaying)
            {
                ui.isSecMonologuePlaying = true;
                windowMonologueOwned = true;
            }
            if (ui.currentDialog != closedWindowCue) return true;
            if (!ReferenceEquals(raisedShutter, null)) return false;
            var shutter = StoreShutterButton.Instance;
            try
            {
                if (ReferenceEquals(shutter, null) || ReferenceEquals(shutter.blockerGameObject, null)
                    || shutter.shutterGameObject == null || !shutter.isActiveAndEnabled) return true;
                // The player can click sleep while the shutter is still descending. Use
                // only the native motion and sound. OpenShutter would start a trading day.
                raisedShutter = shutter;
                shutter.ForceImmediateClose();
                shutter.ToggleShutterDoor();
                if (EmporiumEntry.Instance != null) EmporiumEntry.Instance.ShowFrontArea();
                ui.HideBubbles();
                if (ModHelper.StartCoroutine(ModConstants.ModId, WaitForShutter(ui, shutter, windowTicket)) != null)
                    return false;
            }
            catch (Exception ex) { ModEntry.LogError("Bedtime shutter: " + ex); }
            return true;
        }

        private static IEnumerator WaitForShutter(DialogUIManager ui, StoreShutterButton shutter, object ticket)
        {
            // LerpShutter normally reaches the endpoint in 2.75 game seconds. Resume
            // even if another presentation stops or replaces the shutter mid-animation.
            float elapsed = 0f;
            while (true)
            {
                yield return null;
                if (!ReferenceEquals(ticket, windowTicket) || ui.currentDialog != closedWindowCue) yield break;
                if (shutter == null || !shutter.isActiveAndEnabled || shutter.blockerGameObject == null
                    || shutter.blockerGameObject.transform.localPosition == shutter.blockerEndPosition) break;
                elapsed += Time.deltaTime;
                if (elapsed >= 4f) break;
            }
            closedWindowCue = null;
            ui.ContinueConversation();
        }

        internal static void OnDialogueAborted(DialogUIManager ui)
        {
            if (!Talking) return;
            ResetWindow();
            if (ReferenceEquals(ui, null) || ReferenceEquals(ui.clientBubble, null)) return;
            try
            {
                ui.HideBubbles();
                ui.HideChoiceBubble();
            }
            catch (Exception ex) { ModEntry.LogError("CG window dialogue cleanup: " + ex); }
        }
        internal static void OnExternalDialogueStarted(Dialogue current)
        {
            if (Talking && !IsOwningDialogue(current)) ResetWindow();
        }
        internal static void OnConversationEnded(DialogUIManager ui)
        {
            // Normal completion calls EndConversation on the final node right before ExecuteEndAction.
            // Only treat an early EndConversation on a non-final node as an external abort.
            if (!Talking || ReferenceEquals(ui, null) || ui.currentDialog == null) return;
            bool isTerminal = ui.currentDialog.nextDialogue == null
                && (ui.currentDialog.choices == null || ui.currentDialog.choices.Count == 0);
            if (IsOwningDialogue(ui.currentDialog) && !isTerminal)
                ResetWindow();
        }
        internal static void OnLeaveStore()
        {
            if (Talking)
            {
                var ui = DialogUIManager.Instance;
                if (!ReferenceEquals(ui, null) && !ReferenceEquals(ui.clientBubble, null))
                {
                    try { ui.InterruptDialog(); }
                    catch (Exception ex) { ModEntry.LogError("CG window leave-store interrupt: " + ex); }
                }
                ResetWindow();
            }
            if (StoryPresentation.IsShown) StoryPresentation.Clear();
            NarrationBox.Hide();
        }
        private static void RevealWindowForTalk()
        {
            if (PlayerStore.Instance?.storeState == PlayerStore.StoreState.OPEN) return;
            try
            {
                var shutter = StoreShutterButton.Instance;
                if (ReferenceEquals(shutter, null) || ReferenceEquals(shutter.blockerGameObject, null)) return;
                var parent = shutter.blockerGameObject.transform?.parent;
                if (ReferenceEquals(parent, null)) return;
                var host = parent.gameObject;
                if (!ReferenceEquals(host, null) && host.activeSelf)
                {
                    host.SetActive(false);
                    hiddenShutterBlocker = host;
                }
            }
            catch (Exception ex) { ModEntry.LogError("CG window shutter reveal: " + ex); }
        }
        private static void RestoreWindowShutter()
        {
            var shutter = raisedShutter;
            raisedShutter = null;
            if (!ReferenceEquals(shutter, null))
            {
                try
                {
                    if (shutter != null && PlayerStore.Instance?.storeState != PlayerStore.StoreState.OPEN)
                    {
                        shutter.ForceImmediateClose();
                        if (EmporiumEntry.Instance != null) EmporiumEntry.Instance.HideFrontArea();
                    }
                }
                catch (Exception ex) { ModEntry.LogError("CG window shutter restore animation: " + ex); }
            }
            var host = hiddenShutterBlocker;
            hiddenShutterBlocker = null;
            if (ReferenceEquals(host, null)) return;
            try
            {
                if (host != null && PlayerStore.Instance?.storeState != PlayerStore.StoreState.OPEN)
                    host.SetActive(true);
            }
            catch (Exception ex) { ModEntry.LogError("CG window shutter restore: " + ex); }
        }
        internal static bool WindowTalk(string id, string[] lines, Action finish, string bedtimeCue = null)
        {
            var ui = DialogUIManager.Instance;
            var store = PlayerStore.Instance;
            if (!ReferenceEquals(store, null) && (store.isClientBeingArrested || store.isHandlingShootout)) return false;
            var (lead, companion) = PortraitsFor(id);
            string companionName = CompanionName(companion);
            var first = DialogueFor(id, "intro", lines, companionName);
            if (Talking || ReferenceEquals(ui, null) || first == null) return false;
            if (!ReferenceEquals(store, null) && store.storeState == PlayerStore.StoreState.CLOSED && store.currentClientInstance != null)
            {
                // If the player closed the shutter on a customer and clicked sleep within 4 seconds,
                // dismiss that departing customer now so EndAndClose's delayed coroutine cannot abort WindowTalk.
                try
                {
                    var storeUi = StoreUIManager.Instance;
                    if (!ReferenceEquals(storeUi, null) && !ReferenceEquals(storeUi.clientGameObject, null))
                        storeUi.HideClient();
                    store.DismissCurrentClient(callNextWhenPossible: false, right: true, interruptDialog: true);
                }
                catch (Exception ex) { ModEntry.LogError("CG window closing-client dismiss: " + ex); }
            }
            closedWindowCue = bedtimeCue == null ? null : DialogueFor(id, "bedtime", new[] { bedtimeCue }, companionName);
            var start = closedWindowCue?.SetNextDialogue(first) ?? first;
            var nodes = new HashSet<Dialogue>();
            for (var n = start; n != null && nodes.Add(n); n = n.nextDialogue) n.SetPriority(7);
            var ticket = new object();
            windowTicket = ticket;
            windowNodes = nodes;
            if (!ui.isSecMonologuePlaying)
            {
                // Native ContinueConversation aborts whenever currentClientInstance is null
                // unless monologue mode is active. Own and clear this flag with the window ticket.
                ui.isSecMonologuePlaying = true;
                windowMonologueOwned = true;
            }
            first.SetStartAction(() =>
            {
                if (!ReferenceEquals(windowTicket, ticket)) return;
                windowPortraitsShown = store?.currentClientInstance == null
                    ? StoryPresentation.ShowWindow(lead, companion, companionName)
                    : StoryPresentation.ShowBackups(lead, companion);
                if (windowPortraitsShown) RevealWindowForTalk();
            });
            StoryEngine.OnDialogueFinished(first, () =>
            {
                if (!ReferenceEquals(windowTicket, ticket)) return;
                ResetWindow();
                finish();
            });
            try
            {
                if (ui.StartDialogue(start, forcedStart: true)) return true;
            }
            catch (Exception ex) { ModEntry.LogError("CG window dialogue: " + ex); }
            if (ReferenceEquals(windowTicket, ticket)) ResetWindow();
            return false;
        }
        private static bool HasPostCg(CgChapter c) => c?.PostCg != null && c.PostCg.Length > 0;

        private static HashSet<Dialogue> CollectDialogueNodes(Dialogue start)
        {
            var nodes = new HashSet<Dialogue>();
            var stack = new Stack<Dialogue>();
            if (start != null) stack.Push(start);
            while (stack.Count > 0)
            {
                var n = stack.Pop();
                if (n == null || !nodes.Add(n)) continue;
                if (n.nextDialogue != null) stack.Push(n.nextDialogue);
                if (n.choices != null)
                {
                    for (int i = 0; i < n.choices.Count; i++)
                    {
                        var ch = n.choices[i];
                        if (ch.Item2 != null) stack.Push(ch.Item2);
                    }
                }
            }
            return nodes;
        }

        internal static bool StartCgStageTalk(CgChapter c, Action finish)
        {
            var ui = DialogUIManager.Instance;
            if (Talking || ReferenceEquals(ui, null) || !HasPostCg(c) || !Art.TryGetValue(c.Id, out string cgKey))
                return false;
            Dialogue head = PostCgDialogue(c, companion: null, companionName: null);
            if (head == null) return false;

            var nodes = CollectDialogueNodes(head);
            var ticket = new object();
            windowTicket = ticket;
            windowNodes = nodes;
            if (!ui.isSecMonologuePlaying)
            {
                ui.isSecMonologuePlaying = true;
                windowMonologueOwned = true;
            }

            Action onDone = () =>
            {
                if (!ReferenceEquals(windowTicket, ticket)) return;
                ResetWindow();
                finish?.Invoke();
            };
            foreach (var n in nodes)
            {
                n.SetPriority(7);
                bool isLeaf = n.nextDialogue == null && (n.choices == null || n.choices.Count == 0);
                if (isLeaf)
                {
                    Action prevEnd = n.endAction;
                    n.SetEndAction(() =>
                    {
                        prevEnd?.Invoke();
                        onDone();
                    });
                }
            }

            // A missing or incompatible rendering layer must not skip the actual
            // conversation or its choices. Show cleans up on failure.
            CgStageBackdrop.Show(cgKey, ui);
            try
            {
                if (ui.StartDialogue(head, forcedStart: true)) return true;
            }
            catch (Exception ex) { ModEntry.LogError("CG stage dialogue: " + ex); }
            if (ReferenceEquals(windowTicket, ticket)) ResetWindow();
            return false;
        }
        internal static void Morning()
        {
            if (!Active || EndingPageUI.PageOpen || Talking) return;
            int day = Day;
            if (day <= 0 || Get("wake") != day) return;
            const string stay = "love_night_stay";
            if (!LoveState.A3T2Done || Get(stay) != day - 1)
            {
                Set("wake", -1);
                ModEntry.Log("Skipped wake CG on day " + day + ": missing proposal or previous night's stay.");
                return;
            }
            var c = Find(stay);
            Action done = () => Set("wake", -1);
            Action afterStill = HasPostCg(c)
                ? () => { if (!StartCgStageTalk(c, done)) done(); }
                : done;
            if (!c.ShowStill(afterStill)) afterStill();
        }
        internal static bool AtClosing(Action close)
        {
            var store = PlayerStore.Instance;
            if (!Active || EndingPageUI.PageOpen || store?.currentClientInstance != null) return false;
            var scene = Eligible("maid_stage_soundcheck") ? Find("maid_stage_soundcheck")
                : DayOffAvailable(store) ? Find("love_day_promenade") : null;
            if (scene == null) return false;
            return ClosingWalkIn(scene, close);
        }

        /// <summary>
        /// Closing scenes use the native customer path so the lead walks in from
        /// the street instead of popping into the window as a portrait.  After
        /// the scene and its still, dismiss her and finish the close the player
        /// originally requested.
        /// </summary>
        private static bool ClosingWalkIn(CgChapter scene, Action close)
        {
            var store = PlayerStore.Instance;
            var manager = store?.storeClientManager;
            if (store == null || manager?.clientStack == null
                || store.storeState != PlayerStore.StoreState.OPEN) return false;
            var (lead, companion) = PortraitsFor(scene.Id);
            if (!string.IsNullOrEmpty(companion)) return false;

            var client = EleanorStory.NewEleanorClient("cg_" + scene.Id, lead, StoreClient.ClientIntent.DIALOGUE);
            var dialogue = DialogueFor(scene.Id, "intro", ResolveLines(scene.Intro));
            if (dialogue == null) return false;

            int day = Day;
            Action dismiss = () =>
            {
                closingSceneActive = false;
                if (!ReferenceEquals(store, PlayerStore.Instance) || store.storeState != PlayerStore.StoreState.OPEN) return;
                var current = store.currentClientInstance;
                if (current == null || current.GetClientBlueprint() != client) return;
                StoryEngine.Dismiss();
                if (scene.Id == "love_day_promenade"
                    && !ChapterTradeQueuePatch.OnlyOrdinaryGuestsRemain(store.storeClientManager)) return;
                close?.Invoke();
            };
            Action finish = () =>
            {
                Set(scene.Id, day);
                Action afterStill = HasPostCg(scene)
                    ? () => { if (!StartCgStageTalk(scene, dismiss)) dismiss(); }
                    : dismiss;
                if (!scene.ShowStill(afterStill)) afterStill();
            };
            StoryEngine.Tail(dialogue).SetEndAction(finish);
            client.mainDialogue = dialogue;
            client.CompleteClientCreation();
            ModHelper.SetClientSource(client, ModConstants.ModId);
            manager.AddNextClient(client);
            store.TryCallNextClient();
            if (store.currentClientInstance?.GetClientBlueprint() == client)
            {
                closingSceneActive = true;
                return true;
            }
            manager.clientStack.Remove(client);
            return false;
        }

        private static bool DayOffAvailable(PlayerStore store) => Eligible("love_day_promenade")
            && StoryDirector.PendingChapterForDay(Day) == 0 && !LoveDirector.SerpicoStoryVisitDue(Day)
            && ChapterTradeQueuePatch.OnlyOrdinaryGuestsRemain(store.storeClientManager);

        private static int TradeWindowEnd(string id) => id switch
        {
            "love_trade_wall" => 60,
            "love_trade_kiss" => 68,
            "dual_trade_dice" => 56,
            "dual_trade_brooch" => DualState.SceneDay("dv13") >= 0 ? DualState.SceneDay("dv13") + 3 + StoryDirector.StoryOffset() : 70,
            "maid_trade_shopkeeper" => 50,
            "maid_trade_shutters" => 55,
            "rev_trade_sill" => 57,
            "rev_trade_wrist" => 59,
            _ => 0
        };
        // Avoid putting an optional trade CG in the same daytime queue as a main/daily mod visit,
        // unless today is the final day of its window so a delayed schedule never misses the CG.
        private static bool TradeSpacedToday(string id) => RomanceState.LastQueuedDay != Day || Date >= TradeWindowEnd(id);

        internal static CgChapter TradeDue() => Active && Get("trade") != Day
            ? ChapterScripts.All.FirstOrDefault(c => c.Id.Contains("_trade_") && Eligible(c.Id) && TradeSpacedToday(c.Id)) : null;
        internal static StoreClient Trade(CgChapter c)
        {
            bool seller = c.Id == "love_trade_wall" || c.Id == "maid_trade_shutters" || c.Id == "rev_trade_wrist";
            bool rev = c.Id.StartsWith("rev_");
            bool shopkeeper = c.Id == "maid_trade_shopkeeper";
            var (lead, companion) = PortraitsFor(c.Id);
            var intent = seller ? StoreClient.ClientIntent.SELL : StoreClient.ClientIntent.BUY;
            var client = shopkeeper ? EleanorStory.NewNpcClient("cg_" + c.Id, L.Get("er_name_customer"), lead, EleanorStory.FactionKind.Lower)
                : EleanorStory.NewEleanorClient("cg_" + c.Id, lead, intent, !rev);
            string companionName = companion == null ? null : shopkeeper ? L.Eleanor : L.Get("er_name_lydia");

            Dialogue TradeDialogue(string section, string[] lines)
            {
                var dialogue = DialogueFor(c.Id, section, lines, companionName);
                if (dialogue != null && companion != null)
                    dialogue.SetStartAction(() => StoryPresentation.ShowBackups(companion, backup1Name: companionName));
                return dialogue;
            }

            client.clientIntent = intent;
            client.dismissable = true; // Optional slot: preserve the original walk-in's early-close permission.
            client.mainDialogue = TradeDialogue("intro", ResolveLines(c.Intro));
            if (seller)
            {
                client.SetWholesale(20);
                StoryEngine.OnDialogueFinished(client.mainDialogue, () =>
                {
                    string receipt = P + c.Id + ".stock";
                    if (c.Id == "love_trade_wall")
                        StoryEngine.StockCounter(receipt, true, false, ("scrap_metal", null),
                            ("nuts_metal", null), ("wire", null), ("metal_ingot", TableMaster.materialTable));
                    else
                        StoryEngine.StockCounter(receipt, true, false,
                            (rev ? "wire_cutter" : "screwdriver", null), ("crowbar", null),
                            ("welder", TableMaster.toolTable), ("wire_cutter", TableMaster.toolTable));
                });
            }
            else
            {
                client.SetBudget(300);
                string tag = c.Id == "love_trade_kiss" ? "FOOD" : c.Id == "rev_trade_sill" ? "CONTRABAND" : c.Id == "dual_trade_brooch" ? "LUXURY_ITEM" : c.Id == "maid_trade_shopkeeper" ? "TOOL" : "HOUSEHOLD_GOOD";
                client.clientBuyingTagList.Add(tag);
            }
            bool sold = false;
            client.onItemSold += (item, price) => sold |= item != null && price > 0;
            client.onItemBought += (item, price) => sold |= item != null && price > 0;
            StoryEngine.InterceptDismiss(client, () =>
            {
                var branch = TradeDialogue(sold ? "sold" : "unsold", ResolveLines(sold ? c.Sold : c.Unsold));
                var shared = c.AfterTrade != null && c.AfterTrade.Length > 0
                    ? DialogueFor(c.Id, "after_trade", ResolveLines(c.AfterTrade), companionName)
                    : null;
                if (branch != null && shared != null)
                    StoryEngine.Tail(branch).SetNextDialogue(shared);
                else if (shared != null && companion != null)
                    shared.SetStartAction(() => StoryPresentation.ShowBackups(companion, backup1Name: companionName));
                return branch ?? shared;
            }, () =>
            {
                Set("trade", Day);
                Set(c.Id, Day);
                StoryEngine.ShowMidDialogueCg(
                    next => c.ShowStill(next),
                    () => PostCgDialogue(c, companion, companionName, shopkeeper),
                    () => StoryEngine.Dismiss(callNextWhenPossible: true));
            }, autoDismiss: false);
            client.CompleteClientCreation();
            ModHelper.SetClientSource(client, ModConstants.ModId);
            return client;
        }
        private static Dialogue PostCgDialogue(CgChapter c, string companion, string companionName, bool promoteCompanion = false)
        {
            if (c?.PostCg == null || c.PostCg.Length == 0) return null;
            // The shopkeeper chapter's customer has already left by the CG; keep
            // the post-CG beat on the companion as the visible window figure
            // instead of leaving the customer's main-slot portrait on screen.
            bool companionOnMain = promoteCompanion && !string.IsNullOrEmpty(companion);
            string postCompanion = companionOnMain ? null : companionName;
            Dialogue head = DialogueFor(c.Id, "post", ResolveLines(c.PostCg), postCompanion);
            if (head == null) return null;
            if (c.PostChoices != null && c.PostChoices.Length > 0)
            {
                Dialogue merge = c.PostMerge != null && c.PostMerge.Length > 0
                    ? DialogueFor(c.Id, "post_merge", ResolveLines(c.PostMerge), postCompanion)
                    : null;
                Dialogue prompt = StoryEngine.Tail(head);
                for (int i = 0; i < c.PostChoices.Length; i++)
                {
                    var opt = c.PostChoices[i];
                    Dialogue branch = opt.Reply != null && opt.Reply.Length > 0
                        ? DialogueFor(c.Id, "post_c" + (i + 1), ResolveLines(opt.Reply), postCompanion)
                        : null;
                    if (branch != null && merge != null) StoryEngine.Tail(branch).SetNextDialogue(merge);
                    Dialogue next = branch ?? merge;
                    string label = L.Get(opt.Label);
                    Dialogue reply = StoryEngine.PlayerReply(label, next);
                    prompt.AddChoice(DirectoryMaster.Item("yes"), label, "", reply, null, null);
                }
            }
            if (companionOnMain)
            {
                Action prevStart = head.startAction;
                head.SetStartAction(() =>
                {
                    StoryPresentation.ShowWindow(companion);
                    prevStart?.Invoke();
                });
            }
            else if (companion != null)
            {
                Action prevStart = head.startAction;
                head.SetStartAction(() =>
                {
                    StoryPresentation.ShowBackups(companion, backup1Name: companionName);
                    prevStart?.Invoke();
                });
            }
            return head;
        }
        internal static bool IsChapterClient(StoreClient client) =>
            client?.identifier?.StartsWith(TradeClientPrefix, StringComparison.Ordinal) == true;

        internal static bool RestoreTradePortrait(StoreClient client)
        {
            if (!IsChapterClient(client)) return false;
            var id = client.identifier.Substring(TradeClientPrefix.Length);
            if (!Art.ContainsKey(id)) return false;
            client.spriteName = PortraitCompat.Resolve(PortraitsFor(id).Lead);
            return true;
        }

        private static string ResolveLine(string keyLine)
        {
            if (string.IsNullOrEmpty(keyLine)) return keyLine;
            if (keyLine.StartsWith("切图　", StringComparison.Ordinal)) return keyLine;
            int pos = keyLine.IndexOf('　');
            return pos < 0 ? L.Get(keyLine) : keyLine.Substring(0, pos + 1) + L.Get(keyLine.Substring(pos + 1));
        }

        private static string[] ResolveLines(string[] keyLines)
            => keyLines == null ? null : Array.ConvertAll(keyLines, ResolveLine);

        private static Dialogue DialogueFor(string id, string section, string[] lines, string companionName = null)
        {
            Dialogue root = null, tail = null;
            int index = 0;
            string pendingCgKey = null;
            foreach (string line in lines)
            {
                int pos = line.IndexOf('　');
                string who = line.Substring(0, pos);
                if (who == "切图")
                {
                    pendingCgKey = line.Substring(pos + 1).Trim();
                    continue;
                }
                index++;
                string name = who == "店主" ? L.Player
                    : who == "埃莉诺" ? L.Eleanor
                    : who == "莉迪亚" ? L.Get("er_name_lydia")
                    : who == "索菲娅" ? L.Get("er_name_sophia")
                    : who == "旁白" ? L.Get("er_name_narrator")
                    : who == "客人" ? L.Get("er_name_customer")
                    : who;
                bool companion = name == companionName;
                Dialogue node = StoryEngine.Text(companion ? DialogUIManager.SEC : name, line.Substring(pos + 1));
                if (companion) StoryPresentation.MarkCompanion(node, name);
                PortraitExpression.Apply(node, $"er_cg_{id}_{section}_{index:D2}", name);
                if (!string.IsNullOrEmpty(pendingCgKey))
                {
                    string swapKey = pendingCgKey;
                    pendingCgKey = null;
                    Action prevStart = node.startAction;
                    node.SetStartAction(() =>
                    {
                        CgStageBackdrop.SwapCg(swapKey);
                        prevStart?.Invoke();
                    });
                }
                if (root == null) root = node; else tail.SetNextDialogue(node);
                tail = node;
            }
            return root;
        }
    }
}

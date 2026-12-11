using System;
using System.Collections.Generic;
using UnityEngine;

namespace EleanorRomance
{
    /// <summary>Small helpers shared by all v0.6 chapters.</summary>
    public static class StoryEngine
    {
        /// <summary>Split generated dialogue paragraphs without newer String.Split overloads.</summary>
        public static string[] SplitParagraphs(string text)
        {
            if (string.IsNullOrEmpty(text)) return new string[0];
            var result = new List<string>();
            int start = 0;
            for (int i = 0; i < text.Length; i++)
            {
                if (text[i] != '\n') continue;
                if (i > start) result.Add(text.Substring(start, i - start));
                start = i + 1;
            }
            if (start < text.Length) result.Add(text.Substring(start));
            return result.ToArray();
        }

        public sealed class Choice
        {
            public readonly string Label;
            public readonly string Description;
            public readonly Dialogue Next;
            public readonly Action Action;
            public readonly Func<bool> Enabled;

            public Choice(string label, string description, Dialogue next, Action action, Func<bool> enabled = null)
            {
                Label = label;
                Description = description;
                Next = next;
                Action = action;
                Enabled = enabled;
            }
        }

        public sealed class DealTracker
        {
            public bool Any;
            public bool Fair;
            public bool Discount;
            public bool Overcharge;
            public bool Lowball;
            public int TotalPaid;
            public long TotalBase;

            public void Record(GameItem item, int paid, bool eleanorIsSeller)
            {
                Any = true;
                TotalPaid += Mathf.Max(0, paid);
                long baseValue = item != null ? item.GetBaseValue() : 0;
                if (baseValue <= 0 && item != null) baseValue = item.unitValue;
                if (baseValue <= 0) baseValue = Mathf.Max(1, paid);
                TotalBase += baseValue;

                // Both directions compare against the price shown in the
                // negotiation UI.  Raw GetBaseValue alone ignores retail/
                // market features, so a normal or discounted price can look
                // like an overpayment when divided by base value.
                long marketValue = MarketValue(item, baseValue);
                float marketRatio = paid / (float)marketValue;
                if (eleanorIsSeller)
                {
                    // Player is buying from Eleanor.  Explicit bargain features
                    // carry the player's intent even when the feature is already
                    // included in the displayed price.
                    bool buyingMarkup = HasActiveFeature(item, "bargainBuyingMarkup");
                    bool buyingDiscount = HasActiveFeature(item, "bargainBuyingDiscount")
                        || HasActiveFeature(item, "blackmailDiscount")
                        || HasActiveFeature(item, "threatenDiscount");
                    // A successful inspection/confrontation makes the seller
                    // lower the price themselves.  That is not the player
                    // squeezing her, so do not fall through to the lowball
                    // ratio check.  Native removes this TemporaryBuying
                    // feature only after OnItemSold returns.
                    bool inspectionDiscount = HasActiveFeature(item, "confrontSucessDiscount");
                    if (buyingDiscount) Lowball = true;
                    else if (buyingMarkup) Discount = true;
                    else if (inspectionDiscount) Fair = true;
                    else if (paid > marketValue) Discount = true; // includes native +10% / +20% buying markup
                    // Lowball is a native bargaining action, not a price ratio:
                    // wholesale, market variance and inspection discounts can
                    // all pay below 85% without the player squeezing her.
                    else Fair = true;
                }
                else
                {
                    // Player is selling to Eleanor.
                    bool bargainDiscount = HasActiveFeature(item, "bargainDiscount");
                    bool bargainMarkup = HasActiveFeature(item, "bargainMarkup")
                        || HasActiveFeature(item, "blackmailMarkup")
                        || HasActiveFeature(item, "threatenMarkup");
                    if (bargainMarkup) Overcharge = true;
                    else if (bargainDiscount) Discount = true;
                    else if (marketRatio > 1.25f) Overcharge = true;   // clearly above the displayed market price
                    else if (marketRatio < 0.85f) Discount = true;     // at least 15% below the displayed price
                    else Fair = true;
                }
                StoryDirector.Log("Deal " + (item != null ? item.identifier : "?")
                    + " paid=" + paid + " base=" + baseValue + " market=" + marketValue
                    + " seller=" + eleanorIsSeller + " verdict=" + Dominant);
            }

            private static bool HasActiveFeature(GameItem item, string id)
            {
                if (item == null) return false;
                try
                {
                    ItemFeature feature = item.FindItemFeatureByID(id);
                    return feature != null && !feature.isDisabled;
                }
                catch
                {
                    return false;
                }
            }

            /// <summary>Worst behaviour wins for the reaction line.</summary>
            public char Dominant
            {
                get
                {
                    if (Lowball) return 'L';
                    if (Overcharge) return 'O';
                    if (Discount) return 'D';
                    if (Fair) return 'F';
                    return 'N';
                }
            }
        }

        /// <summary>Price shown by the native negotiation UI, with a safe floor.</summary>
        internal static long MarketValue(GameItem item, long fallback)
        {
            long floor = Math.Max(1L, fallback);
            if (item == null) return floor;
            try
            {
                long value = item.GetNegociatedValue();
                return value > 0 ? value : floor;
            }
            catch
            {
                return floor;
            }
        }

        public static string SpeakerName(StorySpeaker speaker)
        {
            switch (speaker)
            {
                case StorySpeaker.Eleanor: return L.Eleanor;
                case StorySpeaker.Player: return L.Player;
                case StorySpeaker.Mother: return L.Get("er_name_mother");
                case StorySpeaker.Lydia: return L.Get("er_name_lydia");
                case StorySpeaker.Uncle: return L.Get("er_name_uncle");
                case StorySpeaker.Thug: return L.Get("er_name_thug");
                case StorySpeaker.Broker: return L.Get("er_name_broker");
                // The native dialogue dispatcher recognizes SEC, not the
                // localized name. It selects both the officer bubble and the
                // recorder's officer attribution, independently of the client.
                case StorySpeaker.Officer: return "SEC";
                case StorySpeaker.News: return L.Get("er_name_news");
                case StorySpeaker.SecurityNotice: return L.Get("er_name_security_notice");
                default: return L.Get("er_name_narrator");
            }
        }

        public static Dialogue Build(string blockId)
        {
            return BuildFrom(blockId, 0);
        }

        /// <summary>Builds a block without its first line (used when a choice label repeats the player line).</summary>
        public static Dialogue BuildSkipFirst(string blockId)
        {
            return BuildFrom(blockId, 1);
        }

        private static Dialogue BuildFrom(string blockId, int start)
            => BuildSelected(blockId, index => index >= start);

        internal static Dialogue BuildSelected(string blockId, Func<int, bool> include,
            StorySpeaker? backup = null, Action[] starts = null)
        {
            StoryLine[] lines = GetContentBlock(blockId);
            if (lines == null || lines.Length == 0)
            {
                StoryDirector.LogError("Missing story block: " + blockId);
                return null;
            }
            StoryPresentationSpec presentation = StoryV06Content.GetPresentation(blockId);

            Dialogue head = null;
            Dialogue tail = null;
            for (int i = 0; i < lines.Length; i++)
            {
                if (!include(i)) continue;
                StoryLine line = lines[i];
                Dialogue node = ContentLine(line, backup);
                if (starts != null && i < starts.Length && starts[i] != null) node.SetStartAction(starts[i]);
                if (head == null)
                {
                    head = node;
                    tail = node;
                }
                else
                {
                    tail.SetNextDialogue(node);
                    tail = node;
                }
            }
            if (presentation != null && head != null)
                head.SetStartAction(() => StoryPresentation.Apply(presentation));
            return head;
        }

        /// <summary>Returns the first line of the block chain.</summary>
        public static Dialogue Chain(params string[] blockIds)
        {
            Dialogue head = null;
            foreach (string id in blockIds)
            {
                if (head == null) head = Build(id);
                else AppendTo(head, id);
            }
            return head;
        }

        /// <summary>
        /// Appends a content block after the end of the supplied graph and returns
        /// the new tail.  Passing a head or a tail both work.
        /// </summary>
        public static Dialogue Append(Dialogue current, string blockId)
        {
            StoryLine[] lines = GetContentBlock(blockId);
            if (lines == null || lines.Length == 0)
            {
                StoryDirector.LogError("Missing story block: " + blockId);
                return Tail(current);
            }
            StoryPresentationSpec presentation = StoryV06Content.GetPresentation(blockId);

            Dialogue tail = Tail(current);
            Dialogue firstNode = null;
            foreach (StoryLine line in lines)
            {
                Dialogue node = ContentLine(line);
                if (firstNode == null) firstNode = node;
                if (tail == null)
                {
                    tail = node;
                }
                else
                {
                    tail.SetNextDialogue(node);
                    tail = node;
                }
            }
            if (presentation != null && firstNode != null)
                firstNode.SetStartAction(() => StoryPresentation.Apply(presentation));
            return tail;
        }

        private static StoryLine[] GetContentBlock(string blockId)
        {
            return StoryV06Content.Get(blockId);
        }

        private static Dialogue ContentLine(StoryLine line, StorySpeaker? backup = null)
        {
            string realName = SpeakerName(line.Speaker);
            string speaker = line.Speaker == backup ? DialogUIManager.SEC : realName;
            Dialogue node = Text(speaker, L.Get(line.Key));
            if (line.Speaker == backup) StoryPresentation.MarkCompanion(node, realName);
            PortraitExpression.Apply(node, line.Key, realName);
            return node;
        }

        /// <summary>Appends a block to a dialogue graph without changing its head.</summary>
        public static void AppendTo(Dialogue head, string blockId)
        {
            Dialogue tail = Tail(head);
            Append(tail, blockId);
        }

        public static Dialogue Tail(Dialogue head)
        {
            Dialogue current = head;
            while (current != null && current.nextDialogue != null)
            {
                current = current.nextDialogue;
            }
            return current;
        }

        public static Dialogue Text(string speaker, string text)
        {
            return DialogueSpeakers.Mark(new Dialogue().SetText(speaker, text));
        }

        /// <summary>
        /// Native choice bubbles render the next dialogue's plainText, not the
        /// item label. Direct AddChoice calls therefore need a player reply
        /// node; otherwise they display the NPC branch's first line as the
        /// option text.
        /// </summary>
        public static Dialogue PlayerReply(string text, Dialogue next = null)
        {
            Dialogue reply = Text(L.Player, text);
            reply.SetNextDialogue(next);
            return reply;
        }

        public static void AddChoices(Dialogue head, string prompt, params Choice[] choices)
        {
            Dialogue tail = Tail(head);
            Dialogue node = tail.NextDialogue().SetText(L.Player, prompt);
            AddChoicesOn(node, choices);
        }

        public static void AddChoicesOn(Dialogue node, params Choice[] choices)
        {
            foreach (Choice choice in choices)
            {
                Dialogue choiceLine = new Dialogue().SetText(L.Player, choice.Label);
                choiceLine.SetNextDialogue(choice.Next);
                node.AddChoice(
                    DirectoryMaster.Item("yes"),
                    choice.Label,
                    choice.Description,
                    choiceLine,
                    choice.Action,
                    choice.Enabled);
            }
        }

        /// <summary>
        /// Shares one chapter wrap-up between native trade completion and the
        /// player's next-customer button. Build it after the final transaction,
        /// so reactions use the actual prices and stock/budget state.
        /// </summary>
        public static void InterceptDismiss(StoreClient client, Func<Dialogue> build, Action onComplete, bool autoDismiss = true)
        {
            Dialogue completion = null;
            bool built = false;
            bool committed = false;
            bool started = false;
            Action commit = () =>
            {
                if (committed) return;
                committed = true;
                onComplete?.Invoke();
            };
            Func<Dialogue> getCompletion = () =>
            {
                if (built) return completion;
                built = true;
                completion = build();
                if (completion == null) return null;

                completion.SetPriority(7);
                Action start = completion.startAction;
                completion.SetStartAction(() =>
                {
                    started = true;
                    // Prevent new trades or a second bell press during the wrap-up.
                    client.tryInterceptDismiss = null;
                    client.dismissable = false;
                    if (!client.isBusinessComplete) client.CompleteBusiness();
                    start?.Invoke();
                });
                OnDialogueFinished(completion, () =>
                {
                    commit();
                    if (autoDismiss) Dismiss(callNextWhenPossible: true);
                });
                return completion;
            };

            // Native SELL clients can start allDoneDialogue from OnAnyAction
            // immediately after the last item is bought, before the bell or
            // accept-deal hook.  Keep allDoneDialogue refreshed after every
            // trade so the chapter wrap (and its appended blocks, e.g.
            // c03.b007's pendant scene) is not replaced by the generic
            // native "business done" line.
            Action refreshAllDone = () =>
            {
                if (started) return;
                built = false;
                completion = null;
                Dialogue dialogue = getCompletion();
                client.allDoneDialogue = dialogue;
            };
            client.onItemSold += (item, paid) => refreshAllDone();
            client.onItemBought += (item, paid) => refreshAllDone();

            // CompleteClientCreation wires acceptDealDialogue to OnDealAccepted.
            // This event runs before vanilla chooses allDoneDialogue, including
            // wholesale purchases, the last item and an exhausted buyer budget.
            client.onDealAccepted += () =>
            {
                StoreClientInstance current = PlayerStore.Instance?.currentClientInstance;
                if (current == null || current.GetClientBlueprint() != client) return;
                if (client.isBusinessComplete || StoreClientInstance.IsClientBusinessDone(current))
                {
                    client.allDoneDialogue = getCompletion();
                }
            };

            // Some trade visits have no authored wrap. Their native all-done
            // dialogue dismisses the customer without going through the bell.
            client.OnDismiss += () =>
            {
                if (getCompletion() == null) commit();
            };

            // The bell checks dismissable before invoking this interceptor.
            client.dismissable = true;
            Func<bool> tryDismiss = null;
            tryDismiss = () =>
            {
                Dialogue dialogue = getCompletion();
                if (dialogue == null)
                {
                    commit();
                    return false;
                }
                DialogUIManager.Instance.StartDialogue(dialogue, forcedStart: true);
                // A failed start must not dismiss past the wrap or lose the interceptor.
                if (!started) client.tryInterceptDismiss = tryDismiss;
                return true;
            };
            client.tryInterceptDismiss = tryDismiss;
        }

        public static void Dismiss() => Dismiss(callNextWhenPossible: false);

        /// <summary>
        /// Displays an illustration while the active customer remains at the window,
        /// then starts a counter follow-up dialogue when the player continues and
        /// invokes finish once the follow-up ends (or immediately if unavailable).
        /// </summary>
        internal static void ShowMidDialogueCg(Func<Action, bool> showCg, Func<Dialogue> buildPost, Action finish)
        {
            bool finished = false;
            Action done = () =>
            {
                if (finished) return;
                finished = true;
                finish?.Invoke();
            };
            Action resume = () =>
            {
                Dialogue post = buildPost != null ? buildPost() : null;
                if (post == null)
                {
                    done();
                    return;
                }
                post.SetPriority(7);
                OnDialogueFinished(post, done);
                var ui = DialogUIManager.Instance;
                bool started = false;
                if (!ReferenceEquals(ui, null))
                {
                    try { started = ui.StartDialogue(post, forcedStart: true); }
                    catch (Exception ex) { ModEntry.LogError("Post-CG dialogue failed: " + ex); }
                }
                if (!started) done();
            };
            if (showCg == null || !showCg(resume)) resume();
        }

        // Choice prompts end before the player answers. Only terminal responses
        // may commit; a rejoined tail needs just one hook.
        public static void OnDialogueFinished(Dialogue head, Action finish)
        {
            var seen=new System.Collections.Generic.HashSet<Dialogue>();
            var pending=new System.Collections.Generic.Stack<Dialogue>();
            bool done = false;
            pending.Push(head);
            while(pending.Count>0)
            {
                var node=pending.Pop();if(node==null || !seen.Add(node))continue;
                if(node.nextDialogue!=null)pending.Push(node.nextDialogue);
                foreach(var choice in node.choices)pending.Push(choice.Item2);
                if(node.nextDialogue==null && node.choices.Count==0)
                {
                    Action previous = node.endAction;
                    node.SetEndAction(() =>
                    {
                        if (done) return;
                        done = true;
                        previous?.Invoke();
                        finish?.Invoke();
                    });
                }
            }
        }

        internal static void Dismiss(bool callNextWhenPossible)
        {
            try
            {
                if (PlayerStore.Instance != null)
                {
                    PlayerStore.Instance.DismissCurrentClient(callNextWhenPossible: callNextWhenPossible);
                }
            }
            catch (Exception ex)
            {
                StoryDirector.LogError("Dismiss failed: " + ex);
            }
        }

        public static bool HasCash(int amount)
        {
            try { return PlayerStore.Instance != null && PlayerStore.Instance.GetCash() >= amount; }
            catch { return false; }
        }

        public static bool Spend(int amount)
        {
            if (!HasCash(amount)) return false;
            try
            {
                ModHelper.AddCredit(-amount, false);
                return true;
            }
            catch (Exception ex)
            {
                StoryDirector.LogError("Spend failed: " + ex);
                return false;
            }
        }

        public static void AddCredit(int amount)
        {
            try { ModHelper.AddCredit(amount, false); }
            catch (Exception ex) { StoryDirector.LogError("AddCredit failed: " + ex); }
        }

        public static int SecRep() => SafeRep(StoreReputation.GetSecReputation);
        public static int UlRep() => SafeRep(StoreReputation.GetULReputation);
        public static int LlRep() => SafeRep(StoreReputation.GetLLReputation);
        public static int BmRep() => SafeRep(StoreReputation.GetBMReputation);
        public static int RevRep() => SafeRep(StoreReputation.GetRevReputation);

        private static int SafeRep(Func<int> getter)
        {
            try { return getter(); } catch { return 0; }
        }

        public static bool CanPrepareProtection()
        {
            return SecRep() >= 30
                || (UlRep() >= 30 && RomanceState.DriveState != 0)
                || (RomanceState.UncleReported && RomanceState.Savings >= 800);
        }

        public static int PositiveDeals => RomanceState.FairDeals + RomanceState.Discounts;

        public static bool CanConfess()
        {
            if (RomanceState.MotherState != 1) return false;
            if (RomanceState.Route == 3) return false;
            if (RomanceState.Romance == 4) return false;
            bool risk = RomanceState.UncleReported || RomanceState.UncleWarned || RomanceState.Rescued || RomanceState.ThreatRecorded;
            return PositiveDeals >= 3 && risk;
        }

        public static bool NeedReconciliation()
        {
            return RomanceState.KnewTrapUnwarned;
        }

        public static GameItem SpawnForSale(string itemId)
        {
            try
            {
                GameItem item = ItemSpawner.Spawn(itemId);
                if (item == null)
                {
                    StoryDirector.LogError("ItemSpawner returned null: " + itemId);
                    return null;
                }
                PlayerStore.Instance.AddDirectSellingItemToTableMiddle(item);
                return item;
            }
            catch (Exception ex)
            {
                StoryDirector.LogError("SpawnForSale failed for " + itemId + ": " + ex);
                return null;
            }
        }

        // Keep the rolled item and the placement receipt separate. Rebuilding a visit
        // can retry a full counter without changing the draw or replacing sold goods.
        internal static void StockCounter(string receipt, bool secondHand, bool stolen,
            params (string fallback, string table)[] slots)
        {
            for (int i = 0; i < slots.Length; i++)
            {
                string key = receipt + "." + i;
                if (ModHelper.GetModDataBool(ModConstants.ModId, key, false)) continue;
                var slot = slots[i];
                string id = slot.fallback;
                try
                {
                    if (slot.table != null)
                    {
                        string saved = ModHelper.GetModData(ModConstants.ModId, key + ".item");
                        id = string.IsNullOrEmpty(saved) ? TableMaster.Roll(slot.table) : saved;
                        // DirectoryMaster.Item makes a dummy item for an unknown ID.
                        if (string.IsNullOrEmpty(id) || (!DirectoryMaster.Has<GameItem>(id) && !PreBuiltItemHelper.preBuiltItems.ContainsKey(id)))
                            id = slot.fallback;
                        if (id != saved)
                            ModHelper.SetModData(ModConstants.ModId, key + ".item", id);
                    }
                    GameItem item = ItemSpawner.Spawn(id);
                    if (item == null && id != slot.fallback) item = ItemSpawner.Spawn(slot.fallback);
                    if (item == null) { StoryDirector.LogError("Missing sale item for " + key + ": " + id); continue; }
                    if (secondHand) ItemFeatureHelper.SetSecondHand(item);
                    if (!stolen) StolenHelper.RemoveStolenStatus(item);
                    if (PlayerStore.Instance.TryAddDirectSellingItemToTable(item, isOwend: false, isStolen: stolen))
                        ModHelper.SetModDataBool(ModConstants.ModId, key, true);
                }
                catch (Exception ex) { StoryDirector.LogError("Could not offer " + id + " for " + key + ": " + ex); }
            }
        }

        /// <summary>
        /// Vanilla Eleanor9's keepsake, restored as the endgame reward for the
        /// mother-alive routes and as Eleanor's parting gift on route C.
        /// </summary>
        public static void GiveSelfRefillingPerfume()
        {
            if (RomanceState.PerfumeGiven) return;
            try
            {
                var store = PlayerStore.Instance;
                if (store == null) return;
                // Match vanilla Eleanor9: spawn the keepsake as a second-hand
                // item and place it directly on the counter. Inventory limits
                // must not turn the authored ending reward into a lost item.
                GameItem item = DirectoryMaster.Item("self_refilling_neuroactive_perfume", true);
                if (item == null) return;
                item = ItemFeatureHelper.SetSecondHand(item);
                store.AddDirectSellingItemToTableMiddle(item, true);
                RomanceState.PerfumeGiven = true;
                StoryDirector.Log("Self-refilling perfume granted as the endgame keepsake.");
            }
            catch (Exception ex)
            {
                StoryDirector.LogError("Self-refilling perfume grant failed: " + ex);
            }
        }

        public static bool GiveToPlayer(string itemId, Action<GameItem> prepare = null)
        {
            try
            {
                GameItem item = ItemSpawner.Spawn(itemId);
                if (item == null) return false;
                prepare?.Invoke(item);
                return DeliverToPlayer(item);
            }
            catch (Exception ex)
            {
                StoryDirector.LogError("GiveToPlayer failed for " + itemId + ": " + ex);
                return false;
            }
        }

        public static bool DeliverToPlayer(GameItem item)
        {
            if (item == null) return false;
            try
            {
                GeneralHelper.SetItemOwned(item, true);

                int remaining = GraphUtils.TryAcceptAllMid(EmporiumEntry.Instance.frontInvinvElement, item);
                if (remaining > 0)
                {
                    remaining = GraphUtils.TryAcceptAll(EmporiumEntry.Instance.invElement, item, remaining);
                }
                if (remaining > 0)
                {
                    remaining = GraphUtils.TryAcceptAll(EmporiumEntry.Instance.afterhourInventory, item, remaining);
                }
                if (remaining > 0)
                {
                    GraphUtils.DestroyIfUnplaced(item, "Eleanor gift could not be placed");
                    StoryDirector.LogError("GiveToPlayer could not place " + item.identifier + " (inventory full).");
                    return false;
                }
                return true;
            }
            catch (Exception ex)
            {
                StoryDirector.LogError("GiveToPlayer placement failed for " + item.identifier + ": " + ex);
                return false;
            }
        }

        internal static void SettleDriveOutcome()
        {
            if (RomanceState.DriveState == 3 && !RomanceState.DriveBountyPaid)
            {
                var store = PlayerStore.Instance;
                if (store == null) return;
                store.ModCash(300, playSound: false);
                RomanceState.DriveBountyPaid = true;
                StoryDirector.Notify(LocHelper.GetLocalizedMechanic("mech_notify_eleanor_drive_bounty", 300));
            }
            else if (RomanceState.DriveState == 4)
            {
                TryFreeNutrifruit();
            }
            else if (RomanceState.DriveState == 5 && !RomanceState.LeakNewsQueued)
            {
                var manager = StoreStation.Instance?.storeEventManager;
                if (manager == null) return;
                if (!manager.IsEventActive("eleanorLeak") && !manager.IsEventActiveInDay("eleanorLeak", 1))
                    manager.QueueFuturEvent(EventListUnique.CreateEleanorLeakNews(), 1, IsKnown: false);
                RomanceState.LeakNewsQueued = true;
            }
        }

        public static void TryFreeNutrifruit()
        {
            if (RomanceState.DriveState != 4) return;
            FreeNutrifruitOnce("route B");
        }

        /// <summary>Route C publishes the research; apply the vanilla leak world effect.</summary>
        public static void FreeNutrifruitForLeak()
        {
            FreeNutrifruitOnce("route C");
        }

        private static void FreeNutrifruitOnce(string source)
        {
            try
            {
                if (PlayerStore.Instance != null
                    && PlayerStore.Instance.storeClientData != null
                    && PlayerStore.Instance.storeClientData.nutrifruitSeedsFreed)
                {
                    return;
                }

                PlantList.FreeNutrifruit();
                StoryDirector.Log("Nutrifruit seed restriction lifted (" + source + ").");
            }
            catch (Exception ex)
            {
                StoryDirector.LogError("FreeNutrifruit failed (" + source + "): " + ex);
            }
        }
    }
}

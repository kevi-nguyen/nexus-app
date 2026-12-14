import 'react-native-gesture-handler';
import { useState, useEffect } from 'react';
import { StatusBar } from 'expo-status-bar';
import { StyleSheet, View, TouchableOpacity, Text } from 'react-native';
import { GestureHandlerRootView } from 'react-native-gesture-handler';
import { QueryProvider } from './src/api/queryClient';
import { KnowledgeOrbit } from './src/components/KnowledgeOrbit';
import { ChatBottomSheet } from './src/components/ChatBottomSheet';
import { AnimatedBackground } from './src/components/AnimatedBackground';
import { NodeListScreen } from './src/components/NodeListScreen';
import { TodayScreen } from './src/components/TodayScreen';
import { ProfileScreen } from './src/screens/ProfileScreen';
import { MessageSquare, Orbit, List, CalendarClock, UserCircle } from 'lucide-react-native';
import { COLORS } from './src/theme';
import { useUserStore } from './src/store/userStore';

type Tab = 'orbit' | 'nodes' | 'today' | 'profile';

const TAB_CONFIG: { key: Tab; label: string; icon: typeof Orbit }[] = [
  { key: 'orbit', label: 'Orbit', icon: Orbit },
  { key: 'nodes', label: 'Nodes', icon: List },
  { key: 'today', label: 'Today', icon: CalendarClock },
  { key: 'profile', label: 'Profile', icon: UserCircle },
];

export default function App() {
  const [activeTab, setActiveTab] = useState<Tab>('orbit');
  const [chatVisible, setChatVisible] = useState(false);
  const [addNodeVisible, setAddNodeVisible] = useState(false);

  // Bootstrap user profile on mount
  const { loadFromStorage, bootstrap } = useUserStore();
  useEffect(() => {
    loadFromStorage().then(() => bootstrap());
  }, []);

  // Hide FABs when any sheet is open
  const anySheetOpen = chatVisible || addNodeVisible;

  return (
    <GestureHandlerRootView style={{ flex: 1 }}>
      <QueryProvider>
        <View style={styles.container}>
          <StatusBar style="light" />

          {/* ── Tab Content ──────────────────────────────────── */}
          <View style={{ flex: 1 }}>
            {activeTab === 'orbit' && (
              <>
                <AnimatedBackground />
                <KnowledgeOrbit
                  anySheetOpen={anySheetOpen}
                  addNodeVisible={addNodeVisible}
                  setAddNodeVisible={setAddNodeVisible}
                />

                {/* ── Floating Chat Button (Orbit tab only) ────────── */}
                {!anySheetOpen && (
                  <TouchableOpacity
                    style={styles.fab}
                    onPress={() => setChatVisible(true)}
                    activeOpacity={0.8}
                  >
                    <MessageSquare color="#fff" size={24} />
                  </TouchableOpacity>
                )}
              </>
            )}

            {activeTab === 'nodes' && <NodeListScreen />}

            {activeTab === 'today' && <TodayScreen />}

            {activeTab === 'profile' && <ProfileScreen />}
          </View>

          {/* ── Chat Bottom Sheet (Orbit tab only) ───────────── */}
          {activeTab === 'orbit' && (
            <ChatBottomSheet
              visible={chatVisible}
              onClose={() => setChatVisible(false)}
            />
          )}

          {/* ── Bottom Tab Bar ───────────────────────────────── */}
          {!anySheetOpen && (
            <View style={styles.tabBar}>
              {TAB_CONFIG.map((tab) => {
                const isActive = activeTab === tab.key;
                const Icon = tab.icon;
                return (
                  <TouchableOpacity
                    key={tab.key}
                    style={styles.tabItem}
                    onPress={() => setActiveTab(tab.key)}
                    activeOpacity={0.7}
                  >
                    <Icon
                      size={22}
                      color={isActive ? COLORS.accent.cyan : COLORS.text.dim}
                    />
                    <Text
                      style={[
                        styles.tabLabel,
                        isActive && styles.tabLabelActive,
                      ]}
                    >
                      {tab.label}
                    </Text>
                    {isActive && <View style={styles.tabIndicator} />}
                  </TouchableOpacity>
                );
              })}
            </View>
          )}
        </View>
      </QueryProvider>
    </GestureHandlerRootView>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: COLORS.background.primary,
  },
  fab: {
    position: 'absolute',
    bottom: 20, // 20px above tab bar top
    right: 20,
    width: 56,
    height: 56,
    borderRadius: 28,
    backgroundColor: COLORS.accent.cyan,
    alignItems: 'center',
    justifyContent: 'center',
    shadowColor: COLORS.accent.cyan,
    shadowOffset: { width: 0, height: 0 },
    shadowOpacity: 0.6,
    shadowRadius: 12,
    elevation: 8,
    zIndex: 10,
  },
  tabBar: {
    flexDirection: 'row',
    backgroundColor: 'rgba(2, 6, 23, 0.95)',
    borderTopWidth: 1,
    borderTopColor: COLORS.border,
    paddingBottom: 28, // Safe area
    paddingTop: 8,
  },
  tabItem: {
    flex: 1,
    alignItems: 'center',
    justifyContent: 'center',
    paddingVertical: 4,
    position: 'relative',
  },
  tabLabel: {
    color: COLORS.text.dim,
    fontSize: 10,
    fontWeight: '500',
    marginTop: 3,
  },
  tabLabelActive: {
    color: COLORS.accent.cyan,
    fontWeight: '600',
  },
  tabIndicator: {
    position: 'absolute',
    top: -8,
    width: 20,
    height: 2,
    borderRadius: 1,
    backgroundColor: COLORS.accent.cyan,
  },
});

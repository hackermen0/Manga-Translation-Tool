<script lang="ts">
    import { Button } from "$lib";
    import Settings from "@lucide/svelte/icons/settings";
    import ChevronRight from "@lucide/svelte/icons/chevron-right";
    import { Popover, Separator } from 'bits-ui';
    import { themeState } from "$lib";
    import { capitalize } from "$lib/utils";
    import { Appearance, Theme } from "$lib/enums/Theme";
    import LetteringSettings from "./LetteringSettings.svelte";
    import TranslationSettings from "./TranslationSettings.svelte";
    import TranslationUsage from "./TranslationUsage.svelte";

    let menuOpen = $state(false);
    let translationOpen = $state(false);
    let usageOpen = $state(false);

    let themes = [
        {name: "purple", color: "bg-accent-purple"},
        {name: "green", color: "bg-accent-green"},
        {name: "blue", color: "bg-accent-blue"},
        {name: "red", color: "bg-accent-red"},
        {name: "yellow", color: "bg-accent-yellow"},
        {name: "pink", color: "bg-accent-pink"},
    ]

    const themeColorMap: Record<Theme, string> = {
        purple: "bg-accent-purple",
        green: "bg-accent-green",
        blue: "bg-accent-blue",
        red: "bg-accent-red",
        yellow: "bg-accent-yellow",
        pink: "bg-accent-pink"
    };
    
</script>


<!-- Outside the menu, which goes away when a window opens. -->
<TranslationSettings bind:open={translationOpen} />
<TranslationUsage bind:open={usageOpen} />
<div>
    <Popover.Root bind:open={menuOpen}>
			<Popover.Trigger>
				{#snippet child({ props })}
					<Button {...props} variant={"ghost"}>
						<Settings/>
					</Button>
				{/snippet}
    		</Popover.Trigger>
            <Popover.Portal>
                <Popover.Content class="bg-background-light border-2 border-primary-border z-[60] p-4 rounded-lg min-w-80">
                    <div class="flex flex-col gap-2">
                        <div>
                            <span class="font-semibold">Settings</span>
                        </div>
                        <Separator.Root orientation={"horizontal"} class="w-full h-[2px] shrink-0 bg-control"/>
                        <div class="flex flex-col gap-2 w-full">
                            <span class="font-semibold">Translation</span>
                            <Button
                                class="flex flex-row justify-between w-full m-0"
                                variant={"ghost"}
                                onclick={() => {
                                    menuOpen = false;
                                    translationOpen = true;
                                }}
                            >
                                <span>API key and model</span>
                                <ChevronRight/>
                            </Button>
                            <Button
                                class="flex flex-row justify-between w-full m-0"
                                variant={"ghost"}
                                onclick={() => {
                                    menuOpen = false;
                                    usageOpen = true;
                                }}
                            >
                                <span>Usage and costs</span>
                                <ChevronRight/>
                            </Button>
                        </div>
                        <Separator.Root orientation={"horizontal"} class="w-full h-[2px] shrink-0 bg-control"/>
                        <div class="flex flex-col gap-2 w-full">
                            <span class="font-semibold">Lettering</span>
                            <LetteringSettings />
                        </div>
                        <Separator.Root orientation={"horizontal"} class="w-full h-[2px] shrink-0 bg-control"/>
                        <div class="flex flex-col gap-2 w-full">
                            <span class="font-semibold">Appearance</span>
                            <div>
                                <Popover.Root>
                                    <Popover.Trigger>
                                        {#snippet child({ props })}
                                            <Button {...props} class="flex flex-row justify-between w-full m-0" variant={"ghost"}>
                                                <span>{capitalize(themeState.appearance)}</span> 
                                                <ChevronRight/>
                                            </Button>
                                        {/snippet}
                                    </Popover.Trigger>
                                    <Popover.Portal>
                                        <Popover.Content class="bg-background-light border-2 border-primary-border z-[60] p-4 w-full rounded-lg translate-x-54 translate-y-24">
                                            <div class="flex flex-col gap-3">
                                                <Button variant={`${themeState.appearance === 'system' ? 'secondary' : 'ghost'}`} onclick={() => themeState.setAppearance(Appearance.System)}>System</Button>
                                                <Button variant={`${themeState.appearance === 'light' ? 'secondary' : 'ghost'}`} onclick={() => themeState.setAppearance(Appearance.Light)}>Light</Button>
                                                <Button variant={`${themeState.appearance === 'dark' ? 'secondary' : 'ghost'}`} onclick={() => themeState.setAppearance(Appearance.Dark)}>Dark</Button>
                                            </div>
                                        </Popover.Content>
                                    </Popover.Portal>
                                </Popover.Root>
                            </div>
                        </div>
                        <Separator.Root orientation={"horizontal"} class="w-full h-[2px] shrink-0 bg-control"/>
                        <div class="flex flex-col gap-2 w-full">
                            <span class="font-semibold">Theme</span>
                                <Popover.Root>
                                        <Popover.Trigger>
                                            {#snippet child({ props })}
                                                <Button {...props} class="flex flex-row justify-between w-full m-0" variant={"ghost"}>
                                                    <div class={`w-8 h-8 rounded-full border-2 border-line-strong ${themeColorMap[themeState.theme as keyof typeof themeColorMap]}`}></div>
                                                    <ChevronRight/>
                                                </Button>
                                            {/snippet}
                                        </Popover.Trigger>
                                        <Popover.Portal>
                                            <Popover.Content class="bg-background-light border-2 border-primary-border z-[60] p-4 w-full rounded-lg translate-x-72 translate-y-24">
                                                <div class="grid grid-cols-3 gap-3">
                                                    {#each themes as theme}
                                                        <Button
                                                            variant={themeState.theme === theme.name ? 'outline' : 'ghost'}
                                                            class={"hover:bg-control"}
                                                            onclick={() => themeState.setTheme(theme.name as Theme)}
                                                        >
                                                            <div class={`w-8 h-8 rounded-full border-2 border-line-strong ${theme.color}`}></div>
                                                        </Button>
                                                    {/each}
                                                </div>
                                            </Popover.Content>
                                        </Popover.Portal>
                                </Popover.Root>
                        </div>
                    </div>
                </Popover.Content>
            </Popover.Portal>
	</Popover.Root>
</div>
import { apiSaveGlossary } from './EditorApi';
import type { GlossaryTerm } from './EditorTypes';

interface GlossaryState {
    id: string;
    originalText: string;
    translatedText: string;
}

/** Terms the translator must follow, stored with the current workspace. */
class GlossaryStateManager {
    private workspaceId: string | null = null;

    glossaries = $state<Record<string, GlossaryState>>({});
    glossaryList = $derived(Object.values(this.glossaries));

    load(workspaceId: string, terms: GlossaryTerm[]) {
        this.workspaceId = workspaceId;
        this.glossaries = {};
        for (const term of terms) {
            this.insert(term.source, term.target);
        }
    }

    async addGlossary(originalText: string, translatedText: string) {
        const original = originalText.trim();
        const translated = translatedText.trim();
        if (!original || !translated) return;
        this.insert(original, translated);
        await this.save();
    }

    async deleteGlossary(id: string) {
        if (!this.glossaries[id]) return;
        const { [id]: _, ...rest } = this.glossaries;
        this.glossaries = rest;
        await this.save();
    }

    getLength() {
        return this.glossaryList.length;
    }

    private insert(originalText: string, translatedText: string) {
        const id = crypto.randomUUID();
        this.glossaries[id] = { id, originalText, translatedText };
    }

    private async save() {
        if (!this.workspaceId) return;
        const terms = this.glossaryList.map((g) => ({
            source: g.originalText,
            target: g.translatedText
        }));
        try {
            await apiSaveGlossary(this.workspaceId, terms);
        } catch (error) {
            console.error('Failed to save glossary to server', error);
            alert('Failed to save the glossary. Is your FastAPI server running?');
        }
    }
}

export const glossaryStateManager = new GlossaryStateManager();

import { afterEach, describe, expect, it, vi } from 'vitest';
import { createApp, h, nextTick, reactive, ref } from 'vue';
import { EditorState } from '@codemirror/state';
import { undo } from '@codemirror/commands';
import axios from 'axios';
import Editor from './Editor.vue';

describe('editor permissions', () => {
    let app;
    let editor;
    let container;

    async function mountEditor(canEdit, isGit = false) {
        vi.spyOn(axios, 'get').mockResolvedValue({ data: 'file contents' });
        const props = reactive({
            canEdit,
            isGit,
            stack: { last: () => ({ type: 'blob', name: 'file.csv', object: '/file.csv' }) },
            config: { mode: 'default' },
            showBreadcrumb: false,
        });
        const component = ref();
        container = document.createElement('div');
        document.body.appendChild(container);
        app = createApp({ render: () => h(Editor, { ...props, ref: component }) });
        app.component('modal', { template: '<div />' });
        app.mount(container);
        editor = component.value;
        await Promise.resolve();
        await nextTick();
        return props;
    }

    function isReadOnly() {
        return editor.editor.state.facet(EditorState.readOnly);
    }

    function footerButtons() {
        return [...container.querySelectorAll('.cm-footer button')].map(button => button.lastChild.textContent.trim());
    }

    afterEach(() => {
        editor?.editor.destroy();
        app?.unmount();
        container?.remove();
        vi.restoreAllMocks();
    });

    it('updates a direct-open editor when delayed permission arrives, without resetting its state', async () => {
        const props = await mountEditor(null);
        expect(isReadOnly()).toBe(true);
        expect(footerButtons()).toEqual(['Find', 'Settings']);

        props.canEdit = true;
        await nextTick();
        expect(isReadOnly()).toBe(false);
        expect(footerButtons()).toContain('Save');
        expect(footerButtons()).toContain('Find/Replace');

        editor.editor.dispatch({ changes: { from: 0, insert: 'changed ' }, selection: { anchor: 3 } });
        props.canEdit = false;
        await nextTick();
        expect(isReadOnly()).toBe(true);
        expect(footerButtons()).not.toContain('Save');
        expect(editor.getValue()).toBe('changed file contents');
        expect(editor.editor.state.selection.main.anchor).toBe(3);

        props.canEdit = true;
        await nextTick();
        expect(undo(editor.editor)).toBe(true);
        expect(editor.getValue()).toBe('file contents');
    });

    it('opens editable when permission is already granted', async () => {
        await mountEditor(true);
        expect(isReadOnly()).toBe(false);
        expect(footerButtons()).toContain('Save');
    });

    it('keeps git blobs and denied permissions read-only after permission changes', async () => {
        const props = await mountEditor(null, true);
        expect(isReadOnly()).toBe(true);

        props.canEdit = true;
        await nextTick();
        expect(isReadOnly()).toBe(true);
        expect(footerButtons()).toEqual(['Find', 'Settings']);

        props.isGit = false;
        await nextTick();
        expect(isReadOnly()).toBe(false);
        expect(footerButtons()).toContain('Save');

        props.canEdit = false;
        await nextTick();
        expect(isReadOnly()).toBe(true);
        expect(footerButtons()).toEqual(['Find', 'Settings']);

        editor.updateState();
        expect(isReadOnly()).toBe(true);
    });
});

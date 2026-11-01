import type { Loader } from 'astro/loaders';

import source from '../data/ktm2changelog-wip.md?raw';

/** Add the dated sections of the original release notes to the Chinese blog. */
export function withChangelog(posts: Loader): Loader {
  return {
    name: 'blog-with-changelog',
    async load(context) {
      await posts.load(context);

      const dates = [...source.matchAll(/^(\d{4}\/\d{2}\/\d{2})\r?$/gm)];
      const perDay = new Map<string, number>();
      // Number from oldest to newest so prepending another release keeps existing URLs.
      for (let i = dates.length - 1; i >= 0; i--) {
        const match = dates[i];
        const date = match[1];
        const isoDate = date.replaceAll('/', '-');
        const number = (perDay.get(date) ?? 0) + 1;
        perDay.set(date, number);
        const id = `zh-cn/changelog/${isoDate}${number > 1 ? `-${number}` : ''}`;

        const body = source.slice(match.index, dates[i + 1]?.index);
        const notes = body.slice(match[0].length).trim();
        // Some early notes use a plain title. One later release opens with a preface.
        const heading = /^# (.+)$/m.exec(notes) ?? /^(.+)/.exec(notes);
        if (!heading) throw new Error(`Empty changelog entry for ${date}`);
        const title = heading[1];
        const afterHeading = notes.slice(heading.index + heading[0].length);
        const description = afterHeading.trim().split(/\r?\n/)[0] || title;
        const data = await context.parseData({
          id,
          data: { title, description, pubDate: isoDate, tags: ['更新日志'], changelogOrder: i },
        });
        const markdown = heading[0].startsWith('# ') ? notes : '# ' + notes;
        const rendered = await context.renderMarkdown(markdown);
        context.store.set({ id, data, body, rendered });
      }
    },
  };
}

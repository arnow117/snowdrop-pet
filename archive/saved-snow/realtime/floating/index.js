export function setupFloating({ room, controls, onHostChange, say, onKeyDown, resize }) {
  const mainWindow = room.ownerDocument.defaultView;
  const mainDocument = room.ownerDocument;
  if (!mainWindow.documentPictureInPicture) return;

  const button = mainDocument.createElement('button');
  button.type = 'button';
  button.textContent = '桌面悬浮';
  controls.append(button);

  const placeholder = mainDocument.createElement('div');
  placeholder.hidden = true;
  placeholder.style.cssText = 'text-align:center;color:#938575;font-size:13px;line-height:2;letter-spacing:.08em';
  const message = mainDocument.createElement('div');
  message.textContent = '小屋正在桌面陪伴你';
  const recall = mainDocument.createElement('button');
  recall.type = 'button';
  recall.textContent = '回到主窗';
  recall.style.cssText = 'border-radius:18px;padding:8px 16px;margin-top:10px';
  placeholder.append(message, recall);

  let pipWindow = null;
  let opening = false;
  let anchor = null;

  function restore() {
    if (!pipWindow && !anchor) return;
    const previousWindow = pipWindow;
    pipWindow = null;
    if (previousWindow) {
      previousWindow.removeEventListener('resize', resize);
      previousWindow.document.removeEventListener('keydown', onKeyDown);
    }
    if (anchor && anchor.parentNode) anchor.replaceWith(room);
    anchor = null;
    placeholder.remove();
    button.textContent = '桌面悬浮';
    onHostChange(mainWindow);
  }

  function closeFloating() {
    if (!pipWindow) return;
    const previousWindow = pipWindow;
    restore();
    previousWindow.close();
  }

  recall.addEventListener('click', closeFloating);
  button.addEventListener('click', async () => {
    if (pipWindow) {
      closeFloating();
      return;
    }
    if (opening) return;
    opening = true;
    button.disabled = true;
    try {
      const newWindow = await mainWindow.documentPictureInPicture.requestWindow({ width: 420, height: 420 });
      pipWindow = newWindow;
      newWindow.addEventListener('pagehide', restore, { once: true });
      newWindow.document.title = mainDocument.title;
      for (const source of mainDocument.querySelectorAll('style, link[rel="stylesheet"]')) {
        const copy = source.cloneNode(true);
        if (copy.tagName === 'LINK') copy.href = source.href;
        newWindow.document.head.append(copy);
      }
      anchor = mainDocument.createComment('floating room');
      room.before(anchor);
      anchor.after(placeholder);
      placeholder.hidden = false;
      newWindow.document.body.append(room);
      controls.classList.remove('open');
      button.textContent = '回到主窗';
      newWindow.addEventListener('resize', resize);
      newWindow.document.addEventListener('keydown', onKeyDown);
      onHostChange(newWindow);
    } catch (error) {
      if (pipWindow) {
        const failedWindow = pipWindow;
        restore();
        failedWindow.close();
      }
      say('暂时无法打开桌面悬浮窗');
    } finally {
      opening = false;
      button.disabled = false;
    }
  });
}

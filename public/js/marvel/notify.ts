import { Setting } from './settings.js'
import { Cards } from './cards.js'
import { statisticsCardThumbnail } from './statistics-art.js'
import { koHtml, koLabel, koStatistic } from './ko-game.js'
// @ts-ignore
import { Notifications } from '../lib/notifications.js'

export class Notify {

    static notis = new Notifications(document.querySelector(".notifications"));

    static {
        const logo_code = [
            'KeyI', 'KeyR', 'KeyE', 'KeyF',
            'KeyR', 'KeyI', 'KeyX', 'KeyS',
        ];

        let logo_index = 0;
        let logo_code_string = ""

        document.addEventListener('keydown', (event) => {
            if (event.code === logo_code[logo_index]) {
                logo_index++;
                logo_code_string += event.key
                if (logo_index === logo_code.length) {
                    Notify.create("", "", `${logo_code_string.charAt(0).toUpperCase() + logo_code_string.slice(1)} (c)`)
                    logo_index = 0;
                    logo_code_string = ""
                }
            } else {
                logo_index = 0;
                logo_code_string = ""
            }
        });
    }

    static showResponse(text: string) {
        Notify.create("RESPONSE", "debug", text, 2)
    }

    static showAchievement(text: string) {
        if( !Setting.show_achievement ) {
            return
        }
        let div = document.querySelector('#achievement-bar') as HTMLElement
        div.classList.remove('remove')
        div.classList.add('enter')
        div.innerHTML = text
        setTimeout(() => {
            div.classList.remove('enter')
            div.classList.add('remove')
        }, 2000);
    }

    static pause() {
        Notify.notis.pause()
    }

    static unpause() {
        Notify.notis.unpause()
    }

    static create(
        title = "",
        ex_class_name = "",
        description = "",
        duration = 4,
        destroyOnClick = true,
        clickFunction = undefined,
    ) {
        return Notify.notis.create(
            koLabel(title),
            ex_class_name,
            koHtml(description),
            duration,
            destroyOnClick,
            clickFunction
        );
    }

    static showStatisticsText(text: string) {
        if( !Setting.is_debug && Setting.statistics_off ) {
            return
        }

        let class_name = 'statistics'
        let div_test = `<span class='${class_name}'>${text}</span>`
        return Notify.create("STATISTIC", "", div_test)
    }

    static showStatistics(card_id: string, text: string, count: number) {
        if( !Setting.is_debug && Setting.statistics_first && count != 1 ) {
            return
        }
        if( ["PutIntoPlay", "Attached", "Hero"].includes(text)  ) {
            text = "Enters Play"
        }
        // if( ["Discard"].includes(text)  ) {
        //     text = "Defeated"
        // }

        const notification = Notify.showStatisticsText(
            `<span class="statistics-notify-art-placeholder"></span> ${koStatistic(text)} ${count}회`);
        const placeholder = notification?.querySelector('.statistics-notify-art-placeholder');
        if (placeholder) {
            const thumbnail = statisticsCardThumbnail(card_id, Cards.isLandscapeStatisticsCard(card_id), true);
            thumbnail.classList.add('statistics-notify-art');
            placeholder.replaceWith(thumbnail);
            // Image orientation may arrive after the initial toast measurement.
            const card = notification.querySelector('.noticard');
            if (card) {
                const observer = new ResizeObserver(() => {
                    if (!notification.isConnected || notification.classList.contains('out')) {
                        observer.disconnect();
                        return;
                    }
                    notification.style.height = 'calc(0.25rem + ' + card.getBoundingClientRect().height + 'px)';
                });
                observer.observe(card);
                // Toasts normally expire within seconds; bound observer lifetime.
                window.setTimeout(() => observer.disconnect(), 15000);
            }
        }
    }

    static showCommand(text: string) {
        Notify.create("COMMAND", "", text, 2)
    }
}
